"""The expected bytes come from the disassembly of Printer Tools V3.2."""

import unittest
from ipaddress import IPv4Address

from printer_tools import protocol as p


class ProtocolTest(unittest.TestCase):
    def test_commands(self):
        for expected, actual in [
            ("1F 11 04", p.self_test()),
            ("1F 1B 19", p.factory_reset()),
            ("1B 4E 03 00", p.print_mode(False)),
            ("1B 4E 03 01", p.print_mode(True)),
            ("1F 1B 11 01", p.beep(True)),
            ("1F 1B 11 00", p.beep(False)),
            ("1F 1B 12 01", p.cutter(True)),
            ("1B 4E 04 03", p.density(3)),
            ("1B 4E 01 01", p.serial_baud(9600)),
            ("1B 4E 01 05", p.serial_baud(115200)),
            ("1F 1B 1F FA 00", p.font(1)),
            ("1F 1B 1F FA 02", p.font(3)),
            ("1F 11 08 01 03 41 42 43", p.bluetooth_name(p.C58, 1, "ABC")),
            ("1F 11 08 02 03 41 42 43", p.bluetooth_name(p.M58, 2, "ABC")),
            ("1F 11 08 03 41 42 43", p.bluetooth_name(p.MN, 1, "ABC")),
            ("1F 11 09 01 04 31 32 33 34", p.bluetooth_password(p.C80, 1, "1234")),
            ("1F 11 0A 01", p.query_password(p.C58, 1)),
            ("1F 11 0A", p.query_password(p.MN, 1)),
            ("1F 11 0B 02", p.query_bluetooth_baud(p.M58, 2)),
            ("1F 11 0C 01 07", p.bluetooth_baud(p.C58, 1, 921600)),
            ("1F 11 0C 04 39 36 30 30", p.bluetooth_baud(p.MN, 1, 9600)),
            ("1F 11 0C 08 39 36 30 30 2C 30 2C 30", p.bluetooth_baud(p.MN, 1, 9600, bt20=True)),
            ("10 04 13", p.query_network()),
            ("1F 1B 1D 00 C0 A8 01 64", p.set_ip(IPv4Address("192.168.1.100"))),
            ("1F 1B 1D 01 FF FF FF 00", p.set_mask(IPv4Address("255.255.255.0"))),
            ("1F 1B 1D 02 C0 A8 01 01", p.set_gateway(IPv4Address("192.168.1.1"))),
            ("1F 1B 18 00 1A 2B 3C 4D 5E", p.set_mac(p.parse_mac("00:1a:2B:3C:4d:5E"))),
            ("1B 40 AF", p.parse_hex(" 1b 40  aF ")),
        ]:
            with self.subTest(expected=expected):
                self.assertEqual(expected, p.to_hex(actual))

    def test_hex_is_not_truncated_at_256_bytes(self):
        self.assertEqual(1024, len(p.parse_hex("0A " * 1024)))

    def test_leading_zero_is_decimal(self):
        self.assertEqual(IPv4Address("10.0.0.1"), p.parse_ip("010.0.0.1"))

    def test_invalid_input(self):
        for name, call in {
            "hex joined": lambda: p.parse_hex("1B40"),
            "hex one digit": lambda: p.parse_hex("1B 4"),
            "hex sign": lambda: p.parse_hex("+1"),
            "hex empty": lambda: p.parse_hex("  "),
            "hex too long": lambda: p.parse_hex("0A " * 1025),
            "name empty": lambda: p.bluetooth_name(p.C58, 1, ""),
            "name 21 bytes": lambda: p.bluetooth_name(p.C58, 1, "a" * 21),
            "name not encodable": lambda: p.bluetooth_name(p.C58, 1, "\U0001F600"),
            "password 11 bytes": lambda: p.bluetooth_password(p.C58, 1, "1" * 11),
            "position 3": lambda: p.query_password(p.C58, 3),
            "density 5": lambda: p.density(5),
            "font 0": lambda: p.font(0),
            "serial 460800": lambda: p.serial_baud(460800),
            "broadcast ip": lambda: p.set_ip(IPv4Address("255.255.255.255")),
            "ip short": lambda: p.parse_ip("192.168.1"),
            "ip 256": lambda: p.parse_ip("192.168.1.256"),
            "mac short": lambda: p.parse_mac("00:11:22"),
            "mac multicast": lambda: p.set_mac(b"\x01\x02\x03\x04\x05\x06"),
            "mac zero": lambda: p.set_mac(bytes(6)),
            "short reply": lambda: p.parse_network_reply(bytes(17)),
        }.items():
            with self.subTest(name), self.assertRaises(ValueError):
                call()
