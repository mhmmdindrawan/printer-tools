"""Raw access to USB printers through the Windows usbprint.sys device interface."""

import ctypes
import uuid
from collections import namedtuple
from ctypes import wintypes

UsbPrinter = namedtuple("UsbPrinter", "path description")

GUID_USBPRINT = uuid.UUID("28D78FAD-5A12-11D1-AE5B-0000F803A8C2")
PRESENT_INTERFACES = 0x12  # DIGCF_PRESENT | DIGCF_DEVICEINTERFACE
INVALID_HANDLE = ctypes.c_void_p(-1).value
ERROR_IO_PENDING = 997
WAIT_OBJECT_0 = 0


class InterfaceData(ctypes.Structure):
    _fields_ = [("cbSize", wintypes.DWORD), ("guid", ctypes.c_byte * 16),
                ("flags", wintypes.DWORD), ("reserved", ctypes.c_void_p)]


class Overlapped(ctypes.Structure):
    _fields_ = [("internal", ctypes.c_void_p), ("internal_high", ctypes.c_void_p),
                ("offset", wintypes.DWORD), ("offset_high", wintypes.DWORD), ("event", wintypes.HANDLE)]


_setupapi = ctypes.WinDLL("setupapi", use_last_error=True)
_kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)


def _declare(function, result, *arguments):
    function.restype, function.argtypes = result, arguments
    return function


_P, _D, _H, _B = ctypes.c_void_p, wintypes.DWORD, wintypes.HANDLE, wintypes.BOOL
_get_class_devs = _declare(_setupapi.SetupDiGetClassDevsW, _H, _P, wintypes.LPCWSTR, _H, _D)
_enum_interfaces = _declare(_setupapi.SetupDiEnumDeviceInterfaces, _B, _H, _P, _P, _D, _P)
_get_detail = _declare(_setupapi.SetupDiGetDeviceInterfaceDetailW, _B, _H, _P, _P, _D, _P, _P)
_destroy_list = _declare(_setupapi.SetupDiDestroyDeviceInfoList, _B, _H)
_create_file = _declare(_kernel32.CreateFileW, _H, wintypes.LPCWSTR, _D, _D, _P, _D, _D, _H)
_create_event = _declare(_kernel32.CreateEventW, _H, _P, _B, _B, wintypes.LPCWSTR)
_write_file = _declare(_kernel32.WriteFile, _B, _H, _P, _D, _P, _P)
_wait = _declare(_kernel32.WaitForSingleObject, _D, _H, _D)
_cancel = _declare(_kernel32.CancelIo, _B, _H)
_get_result = _declare(_kernel32.GetOverlappedResult, _B, _H, _P, _P, _B)
_close = _declare(_kernel32.CloseHandle, _B, _H)


def _last_error():
    return ctypes.WinError(ctypes.get_last_error())


def list_usb_printers():
    guid = (ctypes.c_byte * 16).from_buffer_copy(GUID_USBPRINT.bytes_le)
    devices = _get_class_devs(guid, None, None, PRESENT_INTERFACES)
    if devices == INVALID_HANDLE:
        raise _last_error()
    printers = []
    try:
        item = InterfaceData(cbSize=ctypes.sizeof(InterfaceData))
        while _enum_interfaces(devices, None, guid, len(printers), ctypes.byref(item)):
            size = wintypes.DWORD()
            _get_detail(devices, ctypes.byref(item), None, 0, ctypes.byref(size), None)
            detail = ctypes.create_string_buffer(max(size.value, 8))
            # cbSize of SP_DEVICE_INTERFACE_DETAIL_DATA_W differs between 64-bit and 32-bit Windows.
            wintypes.DWORD.from_buffer(detail).value = 8 if ctypes.sizeof(ctypes.c_void_p) == 8 else 6
            if not _get_detail(devices, ctypes.byref(item), detail, size, None, None):
                raise _last_error()
            path = ctypes.wstring_at(ctypes.addressof(detail) + 4)
            printers.append(UsbPrinter(path, "USB: " + _describe(path)))
    finally:
        _destroy_list(devices)
    return printers


def _describe(path):
    # \\?\usb#vid_0416&pid_5011#serial#{guid} -> VID_0416&PID_5011 serial
    parts = path.split("#")
    return "%s %s" % (parts[1].upper(), parts[2]) if len(parts) > 2 else path


def write_usb(path, data, timeout):
    handle = _create_file(path, 0xC0000000, 0, None, 3, 0x40000000, None)  # OPEN_EXISTING, overlapped
    if handle == INVALID_HANDLE:
        raise _last_error()
    try:
        if data:
            _write(handle, data, timeout)
    finally:
        _close(handle)


def _write(handle, data, timeout):
    operation = Overlapped(event=_create_event(None, True, False, None))
    written = wintypes.DWORD()
    try:
        if not _write_file(handle, data, len(data), None, ctypes.byref(operation)):
            if ctypes.get_last_error() != ERROR_IO_PENDING:
                raise _last_error()
            if _wait(operation.event, int(timeout * 1000)) != WAIT_OBJECT_0:
                _cancel(handle)
        # Waits for the cancellation too, so the buffers stay valid while the driver uses them.
        done = _get_result(handle, ctypes.byref(operation), ctypes.byref(written), True)
        if not done or written.value != len(data):
            raise OSError("The printer does not accept data. Check that it is on and has paper.")
    finally:
        _close(operation.event)
