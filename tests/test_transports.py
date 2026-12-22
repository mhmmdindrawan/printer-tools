import io
import os
import sys
import threading
import unittest
from unittest import mock

from printer_tools import protocol as p
from printer_tools import transports as t
from tests.fake_printer import FakePrinter


class EthernetTest(unittest.TestCase):
    def setUp(self):
        self.printer = FakePrinter()
        self.addCleanup(self.printer.close)
        self.transport = t.EthernetTransport("127.0.0.1", self.printer.port)

    def test_send(self):
        self.transport.send(p.self_test())
        self.assertEqual(p.self_test(), self.printer.take())

    def test_network_info(self):
        info = self.transport.read_network_info()
        self.assertEqual(("192.168.1.100", "255.255.255.0", "192.168.1.1"), tuple(map(str, info[:3])))
        self.assertEqual("00:1A:2B:3C:4D:5E", p.to_hex(info.mac, ":"))
        self.assertEqual(p.query_network(), self.printer.take())

    def test_no_reply(self):
        self.printer.reply = None
        with mock.patch.object(t, "TIMEOUT", 0.2), self.assertRaises(t.NoReplyError):
            self.transport.read_network_info()

    def test_refused(self):
        self.printer.close()
        with mock.patch.object(t, "TIMEOUT", 1), self.assertRaises(t.PrinterError) as caught:
            self.transport.test()
        self.assertNotIsInstance(caught.exception, t.NoReplyError)


class DeviceTest(unittest.TestCase):
    def test_lists_do_not_fail(self):
        self.assertIsInstance(t.list_serial_ports(), list)
        self.assertIsInstance(t.list_usb_printers(), list)

    def test_missing_devices(self):
        missing = "COM250" if sys.platform == "win32" else "/dev/ttyMISSING"
        with self.assertRaises(t.PrinterError):
            t.SerialTransport(missing, 9600).test()
        device = t.list_usb_printers.__globals__["UsbPrinter"]("/dev/usb/lpMISSING", "missing")
        with self.assertRaises(t.PrinterError):
            t.UsbTransport(device).send(b"x")


@unittest.skipUnless(sys.platform.startswith("linux"), "uses Linux pseudo devices")
class LinuxDeviceTest(unittest.TestCase):
    def test_serial_ports_without_hardware_are_hidden(self):
        ports = [mock.Mock(device=d) for d in ("/dev/ttyUSB0", "/dev/ttyS1", "/dev/ttyS0")]
        types = {"/sys/class/tty/ttyS0/type": "4\n", "/sys/class/tty/ttyS1/type": "0\n"}
        with mock.patch.object(t.list_ports, "comports", return_value=ports), \
                mock.patch("builtins.open", lambda path: io.StringIO(types[path])):
            self.assertEqual(["/dev/ttyS0", "/dev/ttyUSB0"], t.list_serial_ports())

    def test_serial(self):
        import pty
        import tty
        master, slave = pty.openpty()
        self.addCleanup(os.close, master)
        self.addCleanup(os.close, slave)
        tty.setraw(slave)
        data = p.bluetooth_name(p.C58, 1, "ABC") + bytes(range(256))  # no newline translation allowed
        transport = t.SerialTransport(os.ttyname(slave), 115200)
        transport.test()
        transport.send(data)
        self.assertEqual(data, os.read(master, 4096))

    def _fifo(self):
        import tempfile
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        path = os.path.join(folder.name, "lp0")
        os.mkfifo(path)
        return path

    def test_usb_partial_writes(self):
        path, data, got = self._fifo(), os.urandom(300000), []
        reader = os.open(path, os.O_RDONLY | os.O_NONBLOCK)
        os.set_blocking(reader, True)
        writer = os.open(path, os.O_WRONLY)  # keeps the pipe open until everything is read

        def read():
            while sum(map(len, got)) < len(data):
                got.append(os.read(reader, 65536))

        thread = threading.Thread(target=read)
        thread.start()
        from printer_tools.usb_linux import UsbPrinter
        t.UsbTransport(UsbPrinter(path, "fake")).send(data)
        thread.join(5)
        os.close(writer)
        os.close(reader)
        self.assertEqual(data, b"".join(got))

    def test_usb_timeout(self):
        from printer_tools.usb_linux import write_usb
        with self.assertRaises(OSError):
            write_usb(self._fifo(), bytes(1000000), 0.2)
