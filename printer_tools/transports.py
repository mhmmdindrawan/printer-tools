"""Printer connections: serial (including bluetooth serial ports), USB and Ethernet.

The port is opened for each command and closed afterwards, as the original does, so a printer that
was unplugged or power-cycled works again without reconnecting.
"""

import errno
import socket
import sys
import time

import serial
from serial.tools import list_ports

from . import protocol

if sys.platform == "win32":
    from .usb_windows import list_usb_printers, write_usb
else:
    from .usb_linux import list_usb_printers, write_usb

TIMEOUT = 3.0


class PrinterError(Exception):
    """A problem to show to the user."""


class NoReplyError(PrinterError):
    """Connected, but the printer did not return its network settings."""


def list_serial_ports():
    ports = [p.device for p in list_ports.comports() if not _is_empty_slot(p.device)]
    return sorted(ports, key=lambda d: (len(d), d))


def _is_empty_slot(device):
    """Linux creates /dev/ttyS0 to ttyS31 even without hardware; their UART type is then 0."""
    if not device.startswith("/dev/ttyS"):
        return False
    try:
        with open("/sys/class/tty/%s/type" % device[len("/dev/"):]) as f:
            return f.read().strip() == "0"
    except OSError:
        return False


class SerialTransport:
    def __init__(self, port, baud):
        self.port, self.baud = port, baud
        self.name = "%s @ %d" % (port, baud)

    def test(self):
        self._open().close()

    def send(self, data):
        with self._open() as port:
            try:
                port.write(data)
                self._drain(port, len(data))
            except serial.SerialTimeoutException:
                port.reset_output_buffer()  # otherwise closing the port can hang on Linux
                raise PrinterError("The printer does not accept data. Check that it is on and that the cable "
                                   "and baud rate are right.") from None
            time.sleep(0.05)  # let USB/bluetooth serial drivers finish before closing

    def _drain(self, port, pending):
        # flush() has no timeout and blocks forever when the printer holds CTS off.
        deadline = time.monotonic() + TIMEOUT + pending * 10 / self.baud
        while port.out_waiting:
            if time.monotonic() > deadline:
                raise serial.SerialTimeoutException()
            time.sleep(0.01)

    def _open(self):
        try:
            # 8N1 with hardware (CTS) flow control, like the original.
            return serial.Serial(self.port, self.baud, rtscts=True, timeout=TIMEOUT, write_timeout=TIMEOUT)
        except (serial.SerialException, OSError) as e:
            raise PrinterError(_explain(e, "dialout")) from e


class UsbTransport:
    def __init__(self, device):
        self.device = device
        self.name = device.description

    def test(self):
        self._write(b"")

    def send(self, data):
        self._write(data)

    def _write(self, data):
        try:
            write_usb(self.device.path, data, TIMEOUT)
        except OSError as e:
            raise PrinterError(_explain(e, "lp")) from e


class EthernetTransport:
    def __init__(self, address, port=protocol.ETHERNET_PORT):
        self.address = (str(address), port)
        self.name = "%s:%d" % self.address

    def test(self):
        self._open().close()

    def send(self, data):
        with self._open() as s:
            try:
                s.sendall(data)
                s.shutdown(socket.SHUT_WR)
            except OSError as e:
                raise PrinterError("Data send error, please send again! (%s)" % e) from e

    def read_network_info(self):
        with self._open() as s:
            reply = b""
            try:
                s.sendall(protocol.query_network())
                while len(reply) < protocol.NETWORK_REPLY_LENGTH:
                    part = s.recv(protocol.NETWORK_REPLY_LENGTH - len(reply))
                    if not part:
                        break
                    reply += part
            except OSError:
                pass
            if len(reply) < protocol.NETWORK_REPLY_LENGTH:
                raise NoReplyError("The printer did not return its network settings.")
            return protocol.parse_network_reply(reply)

    def _open(self):
        try:
            return socket.create_connection(self.address, timeout=TIMEOUT)
        except OSError as e:
            raise PrinterError("Can not connect the device! %s (%s)" % (self.name, e)) from e


def _explain(error, group):
    code = getattr(error, "errno", None)
    if sys.platform != "win32":
        if code == errno.EACCES:
            return ("%s\n\nYour user may not use this port. Run:\n  sudo usermod -aG %s $USER\n"
                    "then log out and log in again." % (error, group))
        if code == errno.EBUSY:
            return "%s\n\nAnother program (for example a CUPS print job) is using the printer." % error
    return str(error)
