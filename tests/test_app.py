"""Presses the real buttons and checks what a fake printer receives."""

import time
import tkinter as tk
import unittest
from unittest import mock

from printer_tools import app as ui
from printer_tools import protocol as p
from tests.fake_printer import FakePrinter


class Recorder:
    name = "recorder"

    def __init__(self):
        self.sent = []

    def test(self):
        pass

    def send(self, data):
        self.sent.append(data)


class AppTest(unittest.TestCase):
    def setUp(self):
        try:
            self.root = tk.Tk()
        except tk.TclError as e:
            self.skipTest("no display: %s" % e)
        self.addCleanup(self.root.destroy)
        self.app = ui.App(self.root)

    def wait(self):
        deadline = time.monotonic() + 10
        while self.app.busy:
            self.assertLess(time.monotonic(), deadline, "the app is still busy")
            self.root.update()
            time.sleep(0.01)
        self.root.update()

    def press(self, name):
        self.assertFalse(self.app.buttons[name].instate(["disabled"]), name + " is disabled")
        self.app.buttons[name].invoke()
        self.wait()

    def connect(self, transport):
        with mock.patch.object(self.app, "_selected_transport", return_value=transport):
            self.app.connect_button.invoke()
            self.wait()

    def test_ethernet(self):
        printer = FakePrinter()
        self.addCleanup(printer.close)
        self.connect(ui.t.EthernetTransport("127.0.0.1", printer.port))
        self.assertEqual(p.query_network(), printer.take())
        self.assertEqual("192.168.1.100", self.app.ip.get())
        self.assertEqual("00:1A:2B:3C:4D:5E", self.app.mac.get())
        self.assertTrue(self.app.buttons["Set name"].instate(["disabled"]))
        with mock.patch.object(ui.messagebox, "askyesno", return_value=True):
            for name, expected in [("Set IP", "1F 1B 1D 00 C0 A8 01 64"), ("Set mask", "1F 1B 1D 01 FF FF FF 00"),
                                   ("Set gateway", "1F 1B 1D 02 C0 A8 01 01"), ("Set MAC", "1F 1B 18 00 1A 2B 3C 4D 5E"),
                                   ("Self-test page", "1F 11 04"), ("Factory reset", "1F 1B 19")]:
                self.press(name)
                self.assertEqual(expected, p.to_hex(printer.take()), name)
        self.app.connect_button.invoke()
        self.assertEqual("", self.app.ip.get())
        self.assertTrue(self.app.buttons["Self-test page"].instate(["disabled"]))

    def test_serial_and_usb_functions(self):
        a, printer = self.app, Recorder()
        self.connect(printer)
        self.assertTrue(a.buttons["Set IP"].instate(["disabled"]))
        a.bt_name.insert(0, "ABC")
        a.bt_password.insert(0, "1234")
        a.hex.insert(0, "1B 40")
        a.beep.current(1)
        a.font.current(2)
        for name, expected in [("Set name", "1F 11 08 01 03 41 42 43"), ("Set password", "1F 11 09 01 04 31 32 33 34"),
                               ("Set BT baud", "1F 11 0C 01 01"), ("Print password", "1F 11 0A 01"),
                               ("Print BT baud", "1F 11 0B 01"), ("Set mode", "1B 4E 03 00"), ("Set beep", "1F 1B 11 00"),
                               ("Set cutter", "1F 1B 12 01"), ("Set density", "1B 4E 04 03"),
                               ("Set serial baud", "1B 4E 01 05"), ("Set font", "1F 1B 1F FA 02"), ("Send hex", "1B 40")]:
            self.press(name)
            self.assertEqual(expected, p.to_hex(printer.sent.pop()), name)

        a.version.current(p.M58)
        a.version_changed()
        self.assertFalse(a.position.instate(["disabled"]))
        self.press("Print password")
        self.assertEqual("1F 11 0A 02", p.to_hex(printer.sent.pop()))
        a.version.current(p.MN)
        a.version_changed()
        a.bt_type.current(0)
        self.press("Set BT baud")
        self.assertEqual("1F 11 0C 08 39 36 30 30 2C 30 2C 30", p.to_hex(printer.sent.pop()))

    def test_cancel_and_errors_send_nothing(self):
        printer = Recorder()
        self.connect(printer)
        with mock.patch.object(ui.messagebox, "askyesno", return_value=False):
            self.press("Factory reset")
        with mock.patch.object(ui.messagebox, "showerror") as error:
            self.press("Set name")
            printer.send = mock.Mock(side_effect=ui.t.PrinterError("off"))
            self.press("Self-test page")
        self.assertEqual(2, error.call_count)
        self.assertEqual([], printer.sent)
        self.assertFalse(self.app.buttons["Self-test page"].instate(["disabled"]))
