"""Read-only Razer power reports on Windows HID collections."""
import ctypes
from ctypes import wintypes as w
from dataclasses import dataclass
import re
import time

from models import BY_PID, VID, WIRED_ONLY, Model, mouse_name
from win_battery import bluetooth_readings

CMD_BATTERY = 0x80
CMD_CHARGING = 0x84
CLASS_POWER = 0x07
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
hid = ctypes.WinDLL("hid", use_last_error=True)
setupapi = ctypes.WinDLL("setupapi", use_last_error=True)

HANDLE = ctypes.c_void_p
INVALID_HANDLE = ctypes.c_void_p(-1).value

class GUID(ctypes.Structure):
    _fields_ = [("Data1", w.DWORD), ("Data2", w.WORD), ("Data3", w.WORD),
                ("Data4", ctypes.c_ubyte * 8)]


class HIDD_ATTRIBUTES(ctypes.Structure):
    _fields_ = [("Size", w.ULONG), ("VendorID", w.USHORT),
                ("ProductID", w.USHORT), ("VersionNumber", w.USHORT)]


class HIDP_CAPS(ctypes.Structure):
    _fields_ = [("Usage", w.USHORT), ("UsagePage", w.USHORT),
                ("InputReportByteLength", w.USHORT),
                ("OutputReportByteLength", w.USHORT),
                ("FeatureReportByteLength", w.USHORT),
                ("Reserved", w.USHORT * 17),
                ("NumberLinkCollectionNodes", w.USHORT),
                ("NumberInputButtonCaps", w.USHORT),
                ("NumberInputValueCaps", w.USHORT),
                ("NumberInputDataIndices", w.USHORT),
                ("NumberOutputButtonCaps", w.USHORT),
                ("NumberOutputValueCaps", w.USHORT),
                ("NumberOutputDataIndices", w.USHORT),
                ("NumberFeatureButtonCaps", w.USHORT),
                ("NumberFeatureValueCaps", w.USHORT),
                ("NumberFeatureDataIndices", w.USHORT)]


class SP_DEVICE_INTERFACE_DATA(ctypes.Structure):
    _fields_ = [("cbSize", w.DWORD), ("InterfaceClassGuid", GUID),
                ("Flags", w.DWORD), ("Reserved", ctypes.c_void_p)]


setupapi.SetupDiGetClassDevsW.argtypes = [ctypes.POINTER(GUID), w.LPCWSTR, w.HWND, w.DWORD]
setupapi.SetupDiGetClassDevsW.restype = HANDLE
setupapi.SetupDiEnumDeviceInterfaces.argtypes = [
    HANDLE, ctypes.c_void_p, ctypes.POINTER(GUID), w.DWORD,
    ctypes.POINTER(SP_DEVICE_INTERFACE_DATA)]
setupapi.SetupDiEnumDeviceInterfaces.restype = w.BOOL
setupapi.SetupDiGetDeviceInterfaceDetailW.argtypes = [
    HANDLE, ctypes.POINTER(SP_DEVICE_INTERFACE_DATA), ctypes.c_void_p,
    w.DWORD, ctypes.POINTER(w.DWORD), ctypes.c_void_p]
setupapi.SetupDiGetDeviceInterfaceDetailW.restype = w.BOOL
setupapi.SetupDiDestroyDeviceInfoList.argtypes = [HANDLE]

kernel32.CreateFileW.argtypes = [w.LPCWSTR, w.DWORD, w.DWORD, ctypes.c_void_p,
                                 w.DWORD, w.DWORD, HANDLE]
kernel32.CreateFileW.restype = HANDLE
kernel32.CloseHandle.argtypes = [HANDLE]
kernel32.CloseHandle.restype = w.BOOL

hid.HidD_GetHidGuid.argtypes = [ctypes.POINTER(GUID)]
hid.HidD_GetAttributes.argtypes = [HANDLE, ctypes.POINTER(HIDD_ATTRIBUTES)]
hid.HidD_GetPreparsedData.argtypes = [HANDLE, ctypes.POINTER(ctypes.c_void_p)]
hid.HidD_FreePreparsedData.argtypes = [ctypes.c_void_p]
hid.HidP_GetCaps.argtypes = [ctypes.c_void_p, ctypes.POINTER(HIDP_CAPS)]
hid.HidP_GetCaps.restype = w.LONG
hid.HidD_GetProductString.argtypes = [HANDLE, ctypes.c_void_p, w.ULONG]
hid.HidD_SetFeature.argtypes = [HANDLE, ctypes.c_void_p, w.ULONG]
hid.HidD_GetFeature.argtypes = [HANDLE, ctypes.c_void_p, w.ULONG]
hid.HidD_GetHidGuid.restype = None
for _name in ("HidD_GetAttributes", "HidD_GetPreparsedData", "HidD_FreePreparsedData",
              "HidD_GetProductString", "HidD_SetFeature", "HidD_GetFeature"):
    getattr(hid, _name).restype = ctypes.c_ubyte
setupapi.SetupDiDestroyDeviceInfoList.restype = w.BOOL

HIDP_STATUS_SUCCESS = 0x00110000
SHARE_ALL = 0x01 | 0x02
OPEN_EXISTING = 3


def hid_paths():
    """Enumerate present HID collections."""
    guid = GUID()
    hid.HidD_GetHidGuid(ctypes.byref(guid))
    info = setupapi.SetupDiGetClassDevsW(
        ctypes.byref(guid), None, None, 0x02 | 0x10)  # PRESENT | DEVICEINTERFACE
    if not info or info == INVALID_HANDLE:
        return
    try:
        index = 0
        while True:
            data = SP_DEVICE_INTERFACE_DATA()
            data.cbSize = ctypes.sizeof(data)
            if not setupapi.SetupDiEnumDeviceInterfaces(
                    info, None, ctypes.byref(guid), index, ctypes.byref(data)):
                break
            index += 1
            need = w.DWORD()
            setupapi.SetupDiGetDeviceInterfaceDetailW(
                info, ctypes.byref(data), None, 0, ctypes.byref(need), None)
            if need.value < 6:
                continue
            buf = ctypes.create_string_buffer(need.value)
            ctypes.cast(buf, ctypes.POINTER(w.DWORD))[0] = 8 if ctypes.sizeof(HANDLE) == 8 else 6  # sizeof(SP_DEVICE_INTERFACE_DETAIL_DATA_W) on x64
            if not setupapi.SetupDiGetDeviceInterfaceDetailW(
                    info, ctypes.byref(data), buf, need.value, ctypes.byref(need), None):
                continue
            yield ctypes.wstring_at(ctypes.addressof(buf) + 4)  # cbSize(4) + DevicePath
    finally:
        setupapi.SetupDiDestroyDeviceInfoList(info)


def _open(path):
    handle = kernel32.CreateFileW(path, 0, SHARE_ALL, None, OPEN_EXISTING, 0, None)
    if handle and handle != INVALID_HANDLE:
        return handle
    return None


def _close(handle):
    if handle and handle != INVALID_HANDLE:
        kernel32.CloseHandle(handle)


def _caps(handle):
    preparsed = ctypes.c_void_p()
    if not hid.HidD_GetPreparsedData(handle, ctypes.byref(preparsed)):
        return None
    try:
        caps = HIDP_CAPS()
        if hid.HidP_GetCaps(preparsed, ctypes.byref(caps)) != HIDP_STATUS_SUCCESS:
            return None
        return caps
    finally:
        hid.HidD_FreePreparsedData(preparsed)


def _product(handle):
    buf = ctypes.create_unicode_buffer(128)
    if hid.HidD_GetProductString(handle, buf, ctypes.sizeof(buf)):
        return buf.value
    return ""


def _crc(report):
    result = 0
    for byte in report[2:88]:
        result ^= byte
    return result


def _report(command, transaction):
    if command not in (CMD_BATTERY, CMD_CHARGING):
        raise ValueError("Only power status reads are allowed")
    report = bytearray(90)
    report[1] = transaction
    report[5:8] = bytes((2, CLASS_POWER, command))
    report[88] = _crc(report)
    return bytes(report)


def valid_reply(data, command, transaction):
    return (len(data) == 90 and data[1] == transaction and data[5:8] == bytes((2, CLASS_POWER, command))
            and data[88] == _crc(data))


def _query(handle, length, command, transaction):
    request = _report(command, transaction)
    # Windows normally prepends a zero report ID. Some collections expose exactly 90 bytes.
    offset = int(length >= 91)
    tx = ctypes.create_string_buffer(length)
    tx[offset:offset + 90] = request
    if not hid.HidD_SetFeature(handle, tx, length):
        return None
    for _ in range(7):
        time.sleep(0.015)
        rx = ctypes.create_string_buffer(length)
        if not hid.HidD_GetFeature(handle, rx, length):
            break
        data = rx.raw[offset:offset + 90]
        if not valid_reply(data, command, transaction) or data[0] in (0, 1):
            continue
        if data[0] == 2:
            return data[9]
        break
    return None


@dataclass(frozen=True)
class Reading:
    link: str
    percent: int
    charging: bool | None
    pid: int | None = None
    transaction: int | None = None


def read_power(handle, length, model, pid, link, preferred=None):
    order = model.transactions
    if preferred in order:
        order = (preferred,) + tuple(t for t in order if t != preferred)
    for transaction in order:
        raw = _query(handle, length, CMD_BATTERY, transaction)
        if raw is None:
            continue
        charging = None
        if model.charging:
            status = _query(handle, length, CMD_CHARGING, transaction)
            charging = {0: False, 1: True}.get(status)
        return Reading(link, round(raw * 100 / 255), charging, pid, transaction)
    return None


# Reuse successful paths and transactions, never open handles or battery levels.
_preferred = {}
_path_pid = re.compile(r"vid_(?:0002)?1532&pid_([0-9a-f]{4})(?![0-9a-f])", re.I)
_priority = {"USB": 0, "2.4 GHz": 1, "HID": 2, "Bluetooth": 3}


def _candidates(paths):
    candidates = []
    for path in paths:
        match = _path_pid.search(path)
        if not match:
            continue
        pid = int(match.group(1), 16)
        if pid in WIRED_ONLY or pid > 0xFF:
            continue
        model, link = BY_PID.get(pid, (None, "HID"))
        cached, _ = _preferred.get(pid, (None, None))
        rank = (_priority[link], path != cached, "&col" in path.lower())
        candidates.append((rank, path, pid, model, link))
    return sorted(candidates, key=lambda x: x[0])


def _inspect(handle, pid, model, link, log):
    attrs = HIDD_ATTRIBUTES()
    attrs.Size = ctypes.sizeof(attrs)
    if not hid.HidD_GetAttributes(handle, ctypes.byref(attrs)):
        return None
    if attrs.VendorID != VID or attrs.ProductID != pid:
        return None
    caps = _caps(handle)
    if not caps or not 90 <= caps.FeatureReportByteLength <= 1024:
        return None
    if model is None:
        # Restrict unlisted IDs to a mouse collection and a Razer mouse family.
        if (caps.UsagePage, caps.Usage) != (1, 2) or caps.FeatureReportByteLength not in (90, 91):
            return None
        family = mouse_name(_product(handle))
        if not family:
            return None
        model = Model(f"{family} [{pid:04X}]")
    length = caps.FeatureReportByteLength
    previous = _preferred.get(pid, (None, None))[1]
    result = read_power(handle, length, model, pid, link, previous)
    if log:
        status = f"transaction={result.transaction:02X}" if result else "no valid reply"
        log(f"1532:{pid:04X} {model.name} / {link} / feature={length} / {status}")
    if not result and (model.accessory or pid not in BY_PID):
        return None
    return model.name, result


def read_devices(log=None):
    found = {}
    try:
        candidates = _candidates(hid_paths())
    except OSError:
        candidates = []
    active = {item[2] for item in candidates}
    for stale in set(_preferred) - active:
        del _preferred[stale]
    for _, path, pid, model, link in candidates:
        if model and found.get(model.name) is not None:
            continue
        handle = None
        try:
            handle = _open(path)
            if not handle:
                continue
            pair = _inspect(handle, pid, model, link, log)
            if pair is None:
                continue
            name, reading = pair
            if reading is not None:
                _preferred[pid] = path, reading.transaction
                found[name] = reading
            else:
                found.setdefault(name, None)
        except OSError:
            if log:
                log(f"1532:{pid:04X} HID unavailable")
        finally:
            _close(handle)
    try:
        for name, percent in bluetooth_readings():
            if found.get(name) is None:
                found[name] = Reading("Bluetooth", percent, None)
    except OSError:
        if log:
            log("Bluetooth status unavailable")
    return found
