"""Tkinter user interface."""

import queue
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk

from . import protocol as p
from . import transports as t

USB, ETHERNET = "USB", "Ethernet"
CONNECTION_BAUD_RATES = (4800, 9600, 19200, 38400, 115200)


class App(ttk.Frame):
    def __init__(self, root):
        super().__init__(root, padding=8)
        self.root = root
        self.transport = None
        self.busy = False
        self.usb_printers = []
        self.results = queue.Queue()
        self.buttons = {}
        root.title("Printer Tools")
        self.grid(sticky="nsew")
        root.columnconfigure(0, weight=1)
        root.rowconfigure(0, weight=1)

        self._build_connection().grid(row=0, column=0, columnspan=2, sticky="ew")
        self.bluetooth = self._build_bluetooth()
        self.bluetooth.grid(row=1, column=0, sticky="nsew", padx=(0, 8), pady=6)
        self.functions = self._build_functions()
        self.functions.grid(row=1, column=1, sticky="nsew", pady=6)
        self.network = self._build_network()
        self.network.grid(row=2, column=0, sticky="nsew", padx=(0, 8))
        self.raw = self._build_raw()
        self.raw.grid(row=2, column=1, sticky="nsew")
        self._build_log().grid(row=3, column=0, columnspan=2, sticky="nsew", pady=(8, 0))
        self.columnconfigure((0, 1), weight=1, uniform="half")
        self.rowconfigure(3, weight=1)

        self.port.bind("<<ComboboxSelected>>", lambda e: self.update_state())
        self.version.bind("<<ComboboxSelected>>", lambda e: self.version_changed())
        self.version_changed()
        self.refresh()
        self._poll()

    # ---- layout ----

    def _build_connection(self):
        f = ttk.LabelFrame(self, text="Connection", padding=6)
        self.port = self._combo(f, 0, 0, "Port", ())
        self.baud = self._combo(f, 0, 2, "Baud rate", CONNECTION_BAUD_RATES, 4)
        self.usb_device = self._combo(f, 1, 0, "USB printer", ())
        self.printer_ip = self._entry(f, 1, 2, "Printer IP")
        self.printer_ip.insert(0, "192.168.1.100")
        self.refresh_button = ttk.Button(f, text="Refresh", command=self.refresh)
        self.refresh_button.grid(row=1, column=4, sticky="ew", padx=3, pady=1)
        self.connect_button = ttk.Button(f, text="Connect", command=self.toggle_connection)
        self.connect_button.grid(row=0, column=4, sticky="ew", padx=3, pady=1)
        f.columnconfigure((1, 3), weight=1)
        return f

    def _build_bluetooth(self):
        f = self._group("Bluetooth")
        self.version = self._combo(f, 0, 0, "Version", p.VERSIONS, p.C58)
        self.position = self._combo(f, 1, 0, "BT position", ("BT Position 1", "BT Position 2"))
        self.bt_type = self._combo(f, 2, 0, "BT type", ("BT2.0", "BT4.0"), 1)
        self.bt_name = self._entry(f, 3, 0, "Name (max 20 bytes)")
        self.bt_password = self._entry(f, 4, 0, "Password (max 10 bytes)")
        self.bt_baud = self._combo(f, 5, 0, "Baud rate", p.BLUETOOTH_BAUD_RATES)
        self._action(f, 3, 2, "Set name", lambda: p.bluetooth_name(*self._target(), self.bt_name.get()))
        self._action(f, 4, 2, "Set password", lambda: p.bluetooth_password(*self._target(), self.bt_password.get()))
        self._action(f, 5, 2, "Set BT baud", lambda: p.bluetooth_baud(
            *self._target(), int(self.bt_baud.get()), bt20=self.bt_type.current() == 0))
        self._action(f, 6, 1, "Print password", lambda: p.query_password(*self._target()))
        self._action(f, 6, 2, "Print BT baud", lambda: p.query_bluetooth_baud(*self._target()))
        return f

    def _build_functions(self):
        f = self._group("Printer functions")
        self.mode = self._combo(f, 0, 0, "Print mode", ("ASCII", "Chinese"))
        self.beep = self._combo(f, 1, 0, "Beep", ("ON", "OFF"))
        self.cutter = self._combo(f, 2, 0, "Cutter", ("ON", "OFF"))
        self.density = self._combo(f, 3, 0, "Print density",
                                   ("Level 1 (light)", "Level 2 (light)", "Level 3 (dark)", "Level 4 (dark)"), 2)
        self.serial_baud = self._combo(f, 4, 0, "Serial baud", p.PRINTER_BAUD_RATES, 4)
        self.font = self._combo(f, 5, 0, "Font", ("Font 1", "Font 2", "Font 3"))
        self._action(f, 0, 2, "Set mode", lambda: p.print_mode(self.mode.current() == 1))
        self._action(f, 1, 2, "Set beep", lambda: p.beep(self.beep.current() == 0))
        self._action(f, 2, 2, "Set cutter", lambda: p.cutter(self.cutter.current() == 0))
        self._action(f, 3, 2, "Set density", lambda: p.density(self.density.current() + 1))
        self._action(f, 4, 2, "Set serial baud", lambda: p.serial_baud(int(self.serial_baud.get())))
        self._action(f, 5, 2, "Set font", lambda: p.font(self.font.current() + 1))
        self._action(f, 6, 1, "Self-test page", p.self_test)
        self._action(f, 6, 2, "Factory reset", p.factory_reset, "Reset the printer to factory settings?")
        return f

    def _build_network(self):
        f = self._group("Printer network (Ethernet only)")
        self.ip = self._entry(f, 0, 0, "IP")
        self.mask = self._entry(f, 1, 0, "Subnet mask")
        self.gateway = self._entry(f, 2, 0, "Gateway")
        self.mac = self._entry(f, 3, 0, "MAC")
        self._action(f, 0, 2, "Set IP", lambda: p.set_ip(p.parse_ip(self.ip.get())),
                     "Change the printer's IP address?")
        self._action(f, 1, 2, "Set mask", lambda: p.set_mask(p.parse_ip(self.mask.get(), "Subnet mask")),
                     "Change the printer's subnet mask?")
        self._action(f, 2, 2, "Set gateway", lambda: p.set_gateway(p.parse_ip(self.gateway.get(), "Gateway")),
                     "Change the printer's gateway?")
        self._action(f, 3, 2, "Set MAC", lambda: p.set_mac(p.parse_mac(self.mac.get())),
                     "Change the printer's MAC address?\nA wrong value can make it unreachable on the network.")
        return f

    def _build_raw(self):
        f = self._group("Raw data")
        self.hex = self._entry(f, 0, 0, "Hex bytes")
        self._action(f, 0, 2, "Send hex", lambda: p.parse_hex(self.hex.get()))
        ttk.Label(f, text="Example: 1B 40 48 65 6C 6C 6F 0A").grid(row=1, column=0, columnspan=3, sticky="w", padx=3)
        return f

    def _build_log(self):
        f = ttk.Frame(self)
        self.log_text = tk.Text(f, height=5, width=60, state="disabled", wrap="word")
        bar = ttk.Scrollbar(f, command=self.log_text.yview)
        self.log_text.configure(yscrollcommand=bar.set)
        self.log_text.grid(row=0, column=0, sticky="nsew")
        bar.grid(row=0, column=1, sticky="ns")
        f.columnconfigure(0, weight=1)
        f.rowconfigure(0, weight=1)
        return f

    def _group(self, title):
        f = ttk.LabelFrame(self, text=title, padding=4)
        f.columnconfigure(1, weight=1)
        return f

    @staticmethod
    def _combo(parent, row, column, label, values, selected=0):
        ttk.Label(parent, text=label).grid(row=row, column=column, sticky="w", padx=3)
        c = ttk.Combobox(parent, values=[str(v) for v in values], state="readonly", width=16)
        c.grid(row=row, column=column + 1, sticky="ew", padx=3, pady=1)
        if values:
            c.current(selected)
        return c

    @staticmethod
    def _entry(parent, row, column, label):
        ttk.Label(parent, text=label).grid(row=row, column=column, sticky="w", padx=3)
        e = ttk.Entry(parent, width=16)
        e.grid(row=row, column=column + 1, sticky="ew", padx=3, pady=1)
        return e

    def _action(self, parent, row, column, text, build, confirm=None):
        b = ttk.Button(parent, text=text, command=lambda: self.send(text, build, confirm))
        b.grid(row=row, column=column, sticky="ew", padx=3, pady=1)
        self.buttons[text] = b

    # ---- state ----

    def _target(self):
        return self.version.current(), self.position.current() + 1

    def version_changed(self):
        # As in the original: only M58 lets you pick the position (default 2), only MN has a BT type.
        self.position.current(1 if self.version.current() == p.M58 else 0)
        self.update_state()

    def update_state(self):
        ready, port = not self.busy, self.port.get()
        offline = ready and self.transport is None
        ethernet = isinstance(self.transport, t.EthernetTransport)
        online = ready and self.transport is not None
        self.connect_button["text"] = "Connect" if self.transport is None else "Disconnect"
        _enable(self.connect_button, ready)
        _enable(self.refresh_button, offline)
        _enable(self.port, offline)
        _enable(self.baud, offline and port not in (USB, ETHERNET))
        _enable(self.usb_device, offline and port == USB)
        _enable(self.printer_ip, offline and port == ETHERNET)
        # The original sends bluetooth settings over serial/USB only and network settings over Ethernet only.
        for group, enabled in ((self.bluetooth, online and not ethernet), (self.network, online and ethernet),
                               (self.functions, online), (self.raw, online)):
            for widget in group.winfo_children():
                _enable(widget, enabled)
        _enable(self.position, online and not ethernet and self.version.current() == p.M58)
        _enable(self.bt_type, online and not ethernet and self.version.current() == p.MN)

    def refresh(self):
        ports = t.list_serial_ports()
        try:
            self.usb_printers = t.list_usb_printers()
        except OSError as e:
            self.usb_printers = []
            self.log("USB: %s" % e)
        self.port["values"] = [USB, ETHERNET] + ports
        if self.port.get() not in self.port["values"]:
            self.port.current(0)
        self.usb_device["values"] = [d.description for d in self.usb_printers]
        if self.usb_printers:
            self.usb_device.current(0)
        else:
            self.usb_device.set("")
        self.log("Found %d serial port(s) and %d USB printer(s)." % (len(ports), len(self.usb_printers)))
        self.update_state()

    def destroy(self):
        self.after_cancel(self.timer)
        super().destroy()

    # ---- actions ----

    def toggle_connection(self):
        if self.transport is not None:
            self.log("Disconnected from " + self.transport.name)
            self.transport = None
            self._show_network(None)
            self.update_state()
            return
        try:
            transport = self._selected_transport()
        except (ValueError, t.PrinterError) as e:
            self.show_error(e)
            return
        self.log("Connecting to %s ..." % transport.name)

        def work():
            if not isinstance(transport, t.EthernetTransport):
                transport.test()
                return None
            try:
                return transport.read_network_info()
            except t.NoReplyError as e:
                return e

        def done(result):
            self.transport = transport
            self.log("Connected to " + transport.name)
            if isinstance(result, t.NoReplyError):
                self.log("%s You can still send commands." % result)
            else:
                self._show_network(result)

        self._run(work, done)

    def _selected_transport(self):
        port = self.port.get()
        if port == USB:
            if not self.usb_printers:
                raise t.PrinterError("Can not find the USB device! Plug in the printer, then press Refresh.")
            return t.UsbTransport(self.usb_printers[self.usb_device.current()])
        if port == ETHERNET:
            return t.EthernetTransport(p.parse_ip(self.printer_ip.get(), "The printer IP"))
        return t.SerialTransport(port, int(self.baud.get()))

    def _show_network(self, info):
        values = ("",) * 4 if info is None else (info.ip, info.mask, info.gateway, p.to_hex(info.mac, ":"))
        for entry, value in zip((self.ip, self.mask, self.gateway, self.mac), values):
            entry.state(["!disabled"])  # a disabled entry ignores changes
            entry.delete(0, "end")
            entry.insert(0, str(value))

    def send(self, text, build, confirm=None):
        try:
            data = build()
        except ValueError as e:
            self.show_error(e)
            return
        if confirm and not messagebox.askyesno("Printer Tools", confirm, icon="warning", default="no", parent=self.root):
            return
        transport = self.transport
        self._run(lambda: transport.send(data), lambda _: self.log("%s -> %s" % (text, p.to_hex(data))))

    def _run(self, work, done):
        """Runs work in a thread, then done(result) in the UI thread."""
        self.busy = True
        self.update_state()

        def target():
            try:
                self.results.put((done, work(), None))
            except Exception as e:
                self.results.put((done, None, e))

        threading.Thread(target=target, daemon=True).start()

    def _poll(self):
        try:
            done, result, error = self.results.get_nowait()
        except queue.Empty:
            pass
        else:
            self.busy = False
            if error is None:
                done(result)
            self.update_state()
            if error is not None:
                self.show_error(error)
        self.timer = self.after(50, self._poll)

    def show_error(self, error):
        self.log("Error: %s" % error)
        messagebox.showerror("Printer Tools", str(error), parent=self.root)

    def log(self, message):
        self.log_text["state"] = "normal"
        self.log_text.insert("end", time.strftime("%H:%M:%S  ") + message + "\n")
        self.log_text["state"] = "disabled"
        self.log_text.see("end")


def _enable(widget, enabled):
    widget.state(["!disabled" if enabled else "disabled"])


def main():
    root = tk.Tk()
    if root.tk.call("tk", "windowingsystem") == "x11":
        ttk.Style(root).theme_use("clam")  # the default X11 theme looks dated
    App(root)
    root.update_idletasks()
    root.minsize(root.winfo_reqwidth(), root.winfo_reqheight())
    root.mainloop()
