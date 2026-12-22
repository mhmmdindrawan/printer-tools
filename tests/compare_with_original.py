"""Runs the original Printer Tools V3.2 against fake printers and compares its bytes with ours.

Windows only:  python -m tests.compare_with_original path\\to\\Printer_tools_V3.2.exe

Commands go to a named pipe (instead of a COM port) and to 127.0.0.1:9100 (instead of an Ethernet
printer). The original starts with "USB" selected, which is a REAL printer if one is attached, so every
click first checks that a fake printer is selected. "MAC MODIFY" is pressed only without
administrator rights: the original then also runs "arp -d", which Windows refuses for normal users.
"""

import ctypes
import subprocess
import sys
import threading
import time
from ctypes import wintypes
from ipaddress import IPv4Address

from printer_tools import protocol as p
from tests.fake_printer import FakePrinter

PIPE = r"\\.\pipe\printer-tools-compare"
WM_SETTEXT, WM_GETTEXT, WM_COMMAND, CB_SETCURSEL, IPM_SETADDRESS = 0x0C, 0x0D, 0x111, 0x14E, 0x465
PORT = 1001
user32 = ctypes.WinDLL("user32")
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
user32.SendMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, ctypes.c_void_p]
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.GetDlgItem.argtypes, user32.GetDlgItem.restype = [wintypes.HWND, ctypes.c_int], wintypes.HWND
kernel32.CreateNamedPipeW.restype = wintypes.HANDLE
kernel32.ConnectNamedPipe.argtypes = [wintypes.HANDLE, ctypes.c_void_p]
kernel32.ReadFile.argtypes = [wintypes.HANDLE, ctypes.c_void_p, wintypes.DWORD, ctypes.c_void_p, ctypes.c_void_p]
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]


class PipePrinter:
    """The original closes and reopens the port after each command, so several instances listen."""

    def __init__(self):
        self.received = []
        self.changed = threading.Condition()
        for _ in range(4):
            threading.Thread(target=self._serve, daemon=True).start()
        time.sleep(0.2)

    def _serve(self):
        while True:
            pipe = kernel32.CreateNamedPipeW(PIPE, 3, 0, 255, 4096, 4096, 0, None)
            kernel32.ConnectNamedPipe(pipe, None)
            data, buffer, count = b"", ctypes.create_string_buffer(4096), wintypes.DWORD()
            while kernel32.ReadFile(pipe, buffer, 4096, ctypes.byref(count), None):
                data += buffer.raw[:count.value]
            kernel32.CloseHandle(pipe)
            if data:
                with self.changed:
                    self.received.append(data)
                    self.changed.notify_all()

    take = FakePrinter.take


class Original:
    def __init__(self, path):
        self.process = subprocess.Popen([path])
        self.window = None
        deadline = time.monotonic() + 10
        while not self.window and time.monotonic() < deadline:
            time.sleep(0.1)
            self.window = self._find()
        if not self.window:
            raise RuntimeError("The window of the original did not appear")
        time.sleep(0.3)

    def _find(self):
        found = []

        @ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)
        def check(window, _):
            pid = wintypes.DWORD()
            user32.GetWindowThreadProcessId(wintypes.HWND(window), ctypes.byref(pid))
            if pid.value == self.process.pid and user32.GetDlgItem(window, 1003):
                found.append(window)
            return True

        user32.EnumWindows(check, 0)
        return found[0] if found else None

    def send(self, control, message, w=0, l=None):
        return user32.SendMessageW(user32.GetDlgItem(self.window, control), message, w, l)

    def text(self, control, value):
        self.send(control, WM_SETTEXT, 0, ctypes.cast(ctypes.c_wchar_p(value), ctypes.c_void_p))

    def select(self, control, index, notify=False):
        self.send(control, CB_SETCURSEL, index)
        if notify:
            user32.SendMessageW(self.window, WM_COMMAND, 1 << 16 | control, user32.GetDlgItem(self.window, control))

    def address(self, control, value):
        self.send(control, IPM_SETADDRESS, 0, int(IPv4Address(value)))

    def click(self, control):
        port = ctypes.create_unicode_buffer(200)
        self.send(PORT, WM_GETTEXT, 200, ctypes.cast(port, ctypes.c_void_p))
        if port.value not in (PIPE, "Ethernet"):
            raise RuntimeError("Refusing to click: the selected port is %r, not a fake printer" % port.value)
        user32.PostMessageW(self.window, WM_COMMAND, control, user32.GetDlgItem(self.window, control))


def function_cases(o):
    """(name, prepare, button, expected) for commands that work on every connection."""
    yield "self-test", None, 1040, p.self_test()
    yield "factory reset", None, 1047, p.factory_reset()
    for i in range(2):
        yield "print mode %d" % i, lambda: o.select(1032, i), 1041, p.print_mode(i == 1)
        yield "beep %d" % i, lambda: o.select(1033, i), 1043, p.beep(i == 0)
        yield "cutter %d" % i, lambda: o.select(1034, i), 1044, p.cutter(i == 0)
    for i in range(4):
        yield "density %d" % i, lambda: o.select(1035, i), 1042, p.density(i + 1)
    for i, baud in enumerate(p.PRINTER_BAUD_RATES):
        yield "serial baud %d" % baud, lambda: o.select(1046, i), 1045, p.serial_baud(baud)
    for i in range(3):
        yield "font %d" % i, lambda: o.select(1049, i), 1048, p.font(i + 1)
    yield "hex", lambda: o.text(1014, "1b 40 48 0A"), 1015, p.parse_hex("1b 40 48 0A")


def bluetooth_cases(o):
    for version, name in enumerate(p.VERSIONS):
        for position in (1, 2) if version == p.M58 else (1,):
            def prepare():
                o.select(1018, version, notify=True)
                if version == p.M58:
                    o.select(1017, position - 1, notify=True)

            label = "%s position %d: " % (name, position)
            yield label + "query password", prepare, 1008, p.query_password(version, position)
            yield label + "query baud", None, 1013, p.query_bluetooth_baud(version, position)
            yield label + "name", lambda: o.text(1004, "Printer-58"), 1006, p.bluetooth_name(version, position, "Printer-58")
            yield label + "password", lambda: o.text(1005, "1234"), 1007, p.bluetooth_password(version, position, "1234")
            for bt in (0, 1) if version == p.MN else (1,):
                for i, baud in enumerate(p.BLUETOOTH_BAUD_RATES):
                    def prepare_baud():
                        o.select(1019, bt)
                        o.select(1012, i)
                    yield label + "BT%d baud %d" % (bt, baud), prepare_baud, 1011, p.bluetooth_baud(version, position, baud, bt20=bt == 0)


def network_cases(o):
    yield "ip", lambda: o.address(1022, "192.168.1.55"), 1036, p.set_ip(IPv4Address("192.168.1.55"))
    yield "mask", lambda: o.address(1024, "255.255.254.0"), 1038, p.set_mask(IPv4Address("255.255.254.0"))
    if not ctypes.windll.shell32.IsUserAnAdmin():
        mac = "02:1A:2B:3C:4D:5E"

        def prepare_mac():
            for i, part in enumerate(mac.split(":")):
                o.text(1025 + i, part)
        yield "mac", prepare_mac, 1037, p.set_mac(p.parse_mac(mac))
    yield "gateway", lambda: o.address(1023, "192.168.1.254"), 1039, p.set_gateway(IPv4Address("192.168.1.254"))


def main():
    pipe, tcp = PipePrinter(), FakePrinter(9100)
    original = Original(sys.argv[1])
    total = failures = 0

    def run(cases, printer):
        nonlocal total, failures
        for name, prepare, button, expected in cases:
            if prepare:
                prepare()
            original.click(button)
            actual = printer.take(3)  # stops the run if nothing arrives
            time.sleep(0.05)  # let the original reopen its port
            total += 1
            if actual != expected:
                failures += 1
                print("DIFFERENT %s\n  original: %s\n  ours:     %s" % (name, p.to_hex(actual), p.to_hex(expected)))

    try:
        original.text(PORT, PIPE)
        original.click(1003)
        time.sleep(0.5)
        run(function_cases(original), pipe)
        run(bluetooth_cases(original), pipe)
        original.click(1003)  # disconnect
        time.sleep(0.3)

        original.text(PORT, "Ethernet")
        original.address(1021, "127.0.0.1")
        run([("network query", None, 1003, p.query_network())], tcp)
        time.sleep(0.3)
        run(function_cases(original), tcp)
        run(network_cases(original), tcp)
    finally:
        original.process.kill()
    print("%d compared, %d different" % (total, failures))
    return 1 if failures or not total else 0


if __name__ == "__main__":
    sys.exit(main())
