"""Raw access to USB printers through the Linux usblp driver (/dev/usb/lp*)."""

import errno
import glob
import os
import select
import time
from collections import namedtuple

UsbPrinter = namedtuple("UsbPrinter", "path description")


def list_usb_printers():
    paths = sorted(glob.glob("/dev/usb/lp*"), key=lambda p: (len(p), p))
    return [UsbPrinter(p, "USB: " + _describe(p)) for p in paths]


def _describe(path):
    device = os.path.join("/sys/class/usbmisc", os.path.basename(path), "device", "..")
    parts = [_read(os.path.join(device, name)) for name in ("manufacturer", "product")]
    return " ".join([p for p in parts if p] + [path])


def _read(path):
    try:
        with open(path, encoding="utf-8", errors="replace") as f:
            return f.read().strip()
    except OSError:
        return ""


def write_usb(path, data, timeout):
    fd = os.open(path, os.O_RDWR | os.O_NONBLOCK)
    try:
        deadline = time.monotonic() + timeout
        while data:
            if not select.select([], [fd], [], max(0, deadline - time.monotonic()))[1]:
                raise OSError(errno.ETIMEDOUT, "The printer does not accept data. Check that it is on and has paper")
            try:
                data = data[os.write(fd, data):]
            except BlockingIOError:
                time.sleep(0.01)
    finally:
        os.close(fd)
