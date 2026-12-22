"""Byte sequences used by Printer Tools V3.2. See docs/PROTOCOL.md."""

import re
import sys
from collections import namedtuple
from ipaddress import IPv4Address

ETHERNET_PORT = 9100
MAX_NAME_BYTES = 20
MAX_PASSWORD_BYTES = 10
MAX_HEX_BYTES = 1024
NETWORK_REPLY_LENGTH = 18

# Firmware families, in the order of the original "Version choice" list.
MN, C58, C80, M58, M80 = range(5)
VERSIONS = ("MN.C/E-Z0X-XX", "58.C/E-Z0X-XX", "80.C/E-Z0X-XX", "M58.C/E-Z0X-XX", "M80.C/E-Z0X-XX")

PRINTER_BAUD_RATES = (9600, 19200, 38400, 57600, 115200)
BLUETOOTH_BAUD_RATES = PRINTER_BAUD_RATES + (460800, 921600)

# The original sends text in the Windows ANSI code page.
TEXT_ENCODING = "mbcs" if sys.platform == "win32" else "cp1252"

NetworkInfo = namedtuple("NetworkInfo", "ip mask gateway mac")


# ---- printer functions ----

def self_test():
    return b"\x1f\x11\x04"


def factory_reset():
    return b"\x1f\x1b\x19"


def print_mode(chinese):
    return b"\x1b\x4e\x03" + _flag(chinese)


def beep(on):
    return b"\x1f\x1b\x11" + _flag(on)


def cutter(on):
    return b"\x1f\x1b\x12" + _flag(on)


def density(level):
    """level: 1 (light) to 4 (dark)."""
    _check_range(level, 1, 4, "Density level")
    return b"\x1b\x4e\x04" + bytes([level])


def serial_baud(baud):
    return b"\x1b\x4e\x01" + _baud_code(PRINTER_BAUD_RATES, baud)


def font(number):
    """number: 1 to 3."""
    _check_range(number, 1, 3, "Font")
    return b"\x1f\x1b\x1f\xfa" + bytes([number - 1])


# ---- bluetooth ----

def bluetooth_name(version, position, name):
    return _with_text(version, position, 0x08, name, MAX_NAME_BYTES, "bluetooth name")


def bluetooth_password(version, position, password):
    return _with_text(version, position, 0x09, password, MAX_PASSWORD_BYTES, "password")


def query_password(version, position):
    return _header(version, position, 0x0A)


def query_bluetooth_baud(version, position):
    return _header(version, position, 0x0B)


def bluetooth_baud(version, position, baud, bt20=False):
    code = _baud_code(BLUETOOTH_BAUD_RATES, baud)
    header = _header(version, position, 0x0C)
    if version == MN:
        # The MN family forwards the setting to the bluetooth module as text.
        text = str(baud).encode("ascii") + (b",0,0" if bt20 else b"")
        return header + bytes([len(text)]) + text
    return header + code


# ---- ethernet ----

def query_network():
    return b"\x10\x04\x13"


def set_ip(address):
    if address == IPv4Address("255.255.255.255"):
        raise ValueError("IP address is wrong!")
    return b"\x1f\x1b\x1d\x00" + address.packed


def set_mask(address):
    return b"\x1f\x1b\x1d\x01" + address.packed


def set_gateway(address):
    return b"\x1f\x1b\x1d\x02" + address.packed


def set_mac(mac):
    if len(mac) != 6:
        raise ValueError("MAC address must have 6 bytes.")
    # An odd first byte is a multicast address and is never valid for a device.
    if mac[0] & 1 or not any(mac):
        raise ValueError("MAC address is wrong! It must not be all zero and the first byte must be even.")
    return b"\x1f\x1b\x18" + bytes(mac)


def parse_network_reply(reply):
    if len(reply) < NETWORK_REPLY_LENGTH:
        raise ValueError("Incomplete network information from the printer.")
    return NetworkInfo(IPv4Address(reply[0:4]), IPv4Address(reply[4:8]), IPv4Address(reply[8:12]), bytes(reply[12:18]))


# ---- input parsing ----

def parse_ip(text, what="IP address"):
    parts = text.strip().split(".")
    if len(parts) != 4 or not all(re.fullmatch("[0-9]{1,3}", p) and int(p) < 256 for p in parts):
        raise ValueError(what + " is wrong!")
    return IPv4Address(bytes(int(p) for p in parts))


def parse_mac(text):
    parts = re.split("[:\\- ]", text.strip())
    if len(parts) != 6 or not all(re.fullmatch("[0-9A-Fa-f]{2}", p) for p in parts):
        raise ValueError("MAC address is wrong! Example: 00:1A:2B:3C:4D:5E")
    return bytes(int(p, 16) for p in parts)


def parse_hex(text):
    """Two-digit hex bytes separated by spaces, e.g. "1B 40 0A"."""
    parts = text.split()
    if not parts:
        raise ValueError("Please input hex data!")
    if len(parts) > MAX_HEX_BYTES:
        raise ValueError("Too long!")
    for p in parts:
        if not re.fullmatch("[0-9A-Fa-f]{2}", p):
            raise ValueError("'%s' is not a two-digit hex byte. Example: 1B 40 0A" % p)
    return bytes(int(p, 16) for p in parts)


def to_hex(data, separator=" "):
    return separator.join("%02X" % b for b in data)


# ---- helpers ----

def _header(version, position, command):
    _check_range(position, 1, 2, "BT position")
    header = bytes([0x1F, 0x11, command])
    return header if version == MN else header + bytes([position])  # MN has no position byte


def _with_text(version, position, command, text, limit, what):
    if not text:
        raise ValueError("Please input %s!" % what)
    try:
        data = text.encode(TEXT_ENCODING)
    except UnicodeEncodeError:
        raise ValueError("The %s has characters the printer cannot store." % what) from None
    if len(data) > limit:
        raise ValueError("Too long! Maximum is %d bytes." % limit)
    return _header(version, position, command) + bytes([len(data)]) + data


def _baud_code(table, baud):
    if baud not in table:
        raise ValueError("Unsupported baud rate: %s" % baud)
    return bytes([table.index(baud) + 1])


def _flag(on):
    return b"\x01" if on else b"\x00"


def _check_range(value, low, high, what):
    if not low <= value <= high:
        raise ValueError("%s must be %d-%d." % (what, low, high))
