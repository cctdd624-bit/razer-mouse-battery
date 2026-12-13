"""Read the Bluetooth battery percentage Windows already exposes. No pairing or GATT writes."""
import ctypes as c
from ctypes import wintypes as w
from uuid import UUID

from models import mouse_name


class Key(c.Structure):
    _fields_ = [("guid", c.c_ubyte * 16), ("pid", w.DWORD)]

    def __init__(self, guid, pid):
        super().__init__((c.c_ubyte * 16).from_buffer_copy(UUID(guid).bytes_le), pid)


BATTERY = Key("104ea319-6ee2-4701-bd47-8ddbf425bbe5", 2)
FRIENDLY = Key("a45c254e-df1c-4efd-8020-67d146a850e0", 14)
NAME = Key("b725f130-47ef-101a-a5f1-02608c9eebac", 10)
CONNECTED = Key("78c34fc8-104a-4aca-9ea4-524d52996e57", 55)
PRESENT_ENUMERATOR = 0x101
DISCONNECTED = 0x02000000
cm = c.WinDLL("cfgmgr32")
ptr = c.POINTER(w.ULONG)
cm.CM_Get_Device_ID_List_SizeW.argtypes = [ptr, w.LPCWSTR, w.ULONG]
cm.CM_Get_Device_ID_ListW.argtypes = [w.LPCWSTR, w.LPWSTR, w.ULONG, w.ULONG]
cm.CM_Locate_DevNodeW.argtypes = [ptr, w.LPCWSTR, w.ULONG]
cm.CM_Get_DevNode_Status.argtypes = [ptr, ptr, w.ULONG, w.ULONG]
cm.CM_Get_DevNode_PropertyW.argtypes = [w.ULONG, c.POINTER(Key), ptr, c.c_void_p, ptr, w.ULONG]


def _nodes():
    for enumerator in ("BTHLE", "BTHENUM"):
        size = w.ULONG()
        if cm.CM_Get_Device_ID_List_SizeW(c.byref(size), enumerator, PRESENT_ENUMERATOR):
            continue
        if size.value < 2:
            continue
        names = c.create_unicode_buffer(size.value)
        if cm.CM_Get_Device_ID_ListW(enumerator, names, size, PRESENT_ENUMERATOR):
            continue
        for path in names[:].split("\0"):
            if not path:
                continue
            node, flags, problem = w.ULONG(), w.ULONG(), w.ULONG()
            if cm.CM_Locate_DevNodeW(c.byref(node), path, 0):
                continue
            if cm.CM_Get_DevNode_Status(c.byref(flags), c.byref(problem), node, 0):
                continue
            if not (flags.value & DISCONNECTED) and not problem.value:
                yield node.value


def _property(node, key):
    buf = c.create_string_buffer(1024)
    length = w.ULONG(len(buf))
    kind = w.ULONG()
    if cm.CM_Get_DevNode_PropertyW(node, c.byref(key), c.byref(kind), buf, c.byref(length), 0):
        return None
    if kind.value == 0x12:  # DEVPROP_TYPE_STRING
        return buf.raw[:length.value].decode("utf-16-le", "replace").rstrip("\0")
    if length.value == 1:
        if kind.value == 0x11:  # BOOLEAN
            return bool(buf.raw[0])
        if kind.value == 3:  # BYTE
            return buf.raw[0]
    return None


def bluetooth_readings():
    for node in _nodes():
        name = mouse_name(_property(node, FRIENDLY) or _property(node, NAME) or "")
        if not name or _property(node, CONNECTED) is False:
            continue
        level = _property(node, BATTERY)
        if type(level) is int and 0 <= level <= 100:
            yield name, level
