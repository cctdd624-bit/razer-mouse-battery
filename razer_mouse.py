"""Razer Mouse Battery dashboard and Windows tray indicators."""
import argparse
import ctypes
import math
import queue
import threading
import os
import sys
import time
from ctypes import wintypes as w

import battery
import preferences
from battery import GUID, HANDLE, kernel32, read_devices
from models import BY_PID, MODELS, VERSION

user32 = ctypes.WinDLL("user32", use_last_error=True)
gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)

kernel32.GetModuleHandleW.argtypes = [w.LPCWSTR]
kernel32.GetModuleHandleW.restype = HANDLE
kernel32.CreateMutexW.argtypes = [ctypes.c_void_p, w.BOOL, w.LPCWSTR]
kernel32.CreateMutexW.restype = HANDLE
kernel32.GetCurrentThreadId.argtypes = []
kernel32.GetCurrentThreadId.restype = w.DWORD
kernel32.AttachConsole.argtypes = [w.DWORD]
kernel32.AttachConsole.restype = w.BOOL
user32.OpenDesktopW.argtypes = [w.LPCWSTR, w.DWORD, w.BOOL, w.DWORD]
user32.OpenDesktopW.restype = HANDLE
user32.SetThreadDesktop.argtypes = [HANDLE]
user32.SetThreadDesktop.restype = w.BOOL
user32.CloseDesktop.argtypes = [HANDLE]
user32.CloseDesktop.restype = w.BOOL
user32.GetThreadDesktop.argtypes = [w.DWORD]
user32.GetThreadDesktop.restype = HANDLE
user32.GetSystemMetrics.argtypes = [ctypes.c_int]
user32.GetSystemMetrics.restype = ctypes.c_int
user32.PostQuitMessage.argtypes = [ctypes.c_int]
user32.PostQuitMessage.restype = None
user32.KillTimer.argtypes = [w.HWND, ctypes.c_size_t]
user32.KillTimer.restype = w.BOOL
user32.UnregisterClassW.argtypes = [w.LPCWSTR, HANDLE]
user32.UnregisterClassW.restype = w.BOOL

if hasattr(user32, "GetDpiForWindow"):
    user32.GetDpiForWindow.argtypes = [w.HWND]
    user32.GetDpiForWindow.restype = w.UINT
    user32.GetSystemMetricsForDpi.argtypes = [ctypes.c_int, w.UINT]
    user32.GetSystemMetricsForDpi.restype = ctypes.c_int
if hasattr(user32, "SetThreadDpiAwarenessContext"):
    user32.SetThreadDpiAwarenessContext.argtypes = [HANDLE]
    user32.SetThreadDpiAwarenessContext.restype = HANDLE

# ------------------------------------------------------------------ трей
WM_APP = 0x8000
WM_TRAY = WM_APP + 1
WM_BATTERY_READY = WM_APP + 2
WM_SETTINGCHANGE = 0x001A
WM_DISPLAYCHANGE = 0x007E
WM_POWERBROADCAST = 0x0218
WM_COMMAND = 0x0111
WM_TIMER = 0x0113
WM_DESTROY = 0x0002
WM_LBUTTONUP = 0x0202
WM_RBUTTONUP = 0x0205
NIM_ADD, NIM_MODIFY, NIM_DELETE = 0, 1, 2
NIF_MESSAGE, NIF_ICON, NIF_TIP = 1, 2, 4
NIF_INFO = 0x10
NIIF_WARNING, NIIF_RESPECT_QUIET_TIME = 2, 0x80
TIMER_ID = 1
POLL_TIMER_ID = 2
LOW_PERCENT, CRITICAL_PERCENT, RESET_PERCENT = 20, 10, 25

WM_TASKBARCREATED = 0


class NOTIFYICONDATAW(ctypes.Structure):
    _fields_ = [("cbSize", w.DWORD), ("hWnd", w.HWND), ("uID", w.UINT),
                ("uFlags", w.UINT), ("uCallbackMessage", w.UINT),
                ("hIcon", HANDLE), ("szTip", w.WCHAR * 128),
                ("dwState", w.DWORD), ("dwStateMask", w.DWORD),
                ("szInfo", w.WCHAR * 256), ("uVersion", w.UINT),
                ("szInfoTitle", w.WCHAR * 64), ("dwInfoFlags", w.DWORD),
                ("guidItem", GUID), ("hBalloonIcon", HANDLE)]


class WNDCLASSW(ctypes.Structure):
    _fields_ = [("style", w.UINT), ("lpfnWndProc", ctypes.c_void_p),
                ("cbClsExtra", ctypes.c_int), ("cbWndExtra", ctypes.c_int),
                ("hInstance", HANDLE), ("hIcon", HANDLE), ("hCursor", HANDLE),
                ("hbrBackground", HANDLE), ("lpszMenuName", w.LPCWSTR),
                ("lpszClassName", w.LPCWSTR)]


class BITMAPINFOHEADER(ctypes.Structure):
    _fields_ = [("biSize", w.DWORD), ("biWidth", w.LONG), ("biHeight", w.LONG),
                ("biPlanes", w.WORD), ("biBitCount", w.WORD),
                ("biCompression", w.DWORD), ("biSizeImage", w.DWORD),
                ("biXPelsPerMeter", w.LONG), ("biYPelsPerMeter", w.LONG),
                ("biClrUsed", w.DWORD), ("biClrImportant", w.DWORD)]


class BITMAPINFO(ctypes.Structure):
    _fields_ = [("bmiHeader", BITMAPINFOHEADER), ("bmiColors", w.DWORD * 3)]


class ICONINFO(ctypes.Structure):
    _fields_ = [("fIcon", w.BOOL), ("xHotspot", w.DWORD), ("yHotspot", w.DWORD),
                ("hbmMask", HANDLE), ("hbmColor", HANDLE)]


WNDPROC = ctypes.WINFUNCTYPE(ctypes.c_ssize_t, w.HWND, w.UINT, w.WPARAM, w.LPARAM)
LRESULT = ctypes.c_ssize_t

user32.DefWindowProcW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
user32.DefWindowProcW.restype = LRESULT
user32.RegisterClassW.argtypes = [ctypes.POINTER(WNDCLASSW)]
user32.RegisterClassW.restype = w.WORD
user32.CreateWindowExW.argtypes = [w.DWORD, w.LPCWSTR, w.LPCWSTR, w.DWORD,
                                   ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
                                   w.HWND, HANDLE, HANDLE, ctypes.c_void_p]
user32.CreateWindowExW.restype = w.HWND
user32.DestroyWindow.argtypes = [w.HWND]
user32.SetTimer.argtypes = [w.HWND, ctypes.c_size_t, w.UINT, ctypes.c_void_p]
user32.SetTimer.restype = ctypes.c_size_t
user32.CreatePopupMenu.restype = HANDLE
user32.AppendMenuW.argtypes = [HANDLE, w.UINT, ctypes.c_size_t, w.LPCWSTR]
user32.TrackPopupMenu.argtypes = [HANDLE, w.UINT, ctypes.c_int, ctypes.c_int,
                                  ctypes.c_int, w.HWND, ctypes.c_void_p]
user32.TrackPopupMenu.restype = ctypes.c_int
user32.DestroyMenu.argtypes = [HANDLE]
user32.CreateIconIndirect.argtypes = [ctypes.POINTER(ICONINFO)]
user32.CreateIconIndirect.restype = HANDLE
user32.DestroyIcon.argtypes = [HANDLE]
user32.GetCursorPos.argtypes = [ctypes.POINTER(w.POINT)]
user32.SetForegroundWindow.argtypes = [w.HWND]
user32.RegisterWindowMessageW.argtypes = [w.LPCWSTR]
user32.RegisterWindowMessageW.restype = w.UINT
user32.FindWindowW.argtypes = [w.LPCWSTR, w.LPCWSTR]
user32.FindWindowW.restype = w.HWND
user32.PostMessageW.argtypes = [w.HWND, w.UINT, w.WPARAM, w.LPARAM]
user32.PostMessageW.restype = w.BOOL
user32.MessageBoxW.argtypes = [w.HWND, w.LPCWSTR, w.LPCWSTR, w.UINT]
user32.MessageBoxW.restype = ctypes.c_int

shell32.Shell_NotifyIconW.argtypes = [w.DWORD, ctypes.POINTER(NOTIFYICONDATAW)]
shell32.Shell_NotifyIconW.restype = w.BOOL

gdi32.CreateDIBSection.argtypes = [HANDLE, ctypes.POINTER(BITMAPINFO), w.UINT,
                                   ctypes.POINTER(ctypes.c_void_p), HANDLE, w.DWORD]
gdi32.CreateDIBSection.restype = HANDLE
gdi32.CreateCompatibleDC.argtypes = [HANDLE]
gdi32.CreateCompatibleDC.restype = HANDLE
gdi32.CreateBitmap.argtypes = [ctypes.c_int, ctypes.c_int, w.UINT, w.UINT, ctypes.c_void_p]
gdi32.CreateBitmap.restype = HANDLE
gdi32.DeleteObject.argtypes = [HANDLE]
gdi32.DeleteDC.argtypes = [HANDLE]

_state = {"hwnd": None, "alerts": True, "polling": False, "closing": False, "worker": None}
_icons = {}
_history = {}
_results = queue.Queue()
_wndproc = None
_dashboard = None
_language = "ru" if kernel32.GetUserDefaultUILanguage() & 0x3ff == 0x19 else "en"


def tr(en, ru):
    return ru if _language == "ru" else en


def _device_states():
    return tuple(_icons.values())


FONT_3x7 = {
    '1': ('010', '110', '010', '010', '010', '010', '111'),
    '0': ('111', '101', '101', '101', '101', '101', '111'),
}


# Wider digits use the extra interior width without changing the tray cell size.
FONT_5x7 = {
    '0': ('01110', '10001', '10001', '10001', '10001', '10001', '01110'),
    '1': ('00100', '01100', '00100', '00100', '00100', '00100', '01110'),
    '2': ('01110', '10001', '00001', '00110', '01000', '10000', '11111'),
    '3': ('11110', '00001', '00001', '01110', '00001', '00001', '11110'),
    '4': ('10001', '10001', '10001', '11111', '00001', '00001', '00001'),
    '5': ('11111', '10000', '10000', '11110', '00001', '00001', '11110'),
    '6': ('01110', '10000', '10000', '11110', '10001', '10001', '01110'),
    '7': ('11111', '00001', '00001', '00010', '00100', '00100', '00100'),
    '8': ('01110', '10001', '10001', '01110', '10001', '10001', '01110'),
    '9': ('01110', '10001', '10001', '01111', '00001', '00001', '01110'),
    '?': ('01110', '10001', '00001', '00110', '00100', '00000', '00100'),
}


FONT_6x7 = {character: tuple(row[:3] + row[2:] for row in rows)
            for character, rows in FONT_5x7.items()}

def render_icon_pixels(pct, charging, connected=True, size=16):
    """Return premultiplied ARGB pixels at the requested native tray size."""
    size = max(16, min(64, int(size)))
    pct = max(0, min(100, int(pct)))
    supersample = 4
    edge = size * supersample
    scale = edge / 16
    canvas = [[0] * edge for _ in range(edge)]
    body = 0xFF141C28
    frame = 0xFF76E5B2 if connected else 0xFF8290A3
    white = 0xFFF4F8FF if connected else 0xFFA0ADBE
    accent = (0xFFFF5B69 if pct <= LOW_PERCENT else
              0xFFFFBE55 if pct <= 50 else 0xFF6BEA78)
    if not connected:
        accent = 0xFF536176

    def rounded_rect(x0, y0, x1, y1, radius, color):
        radius = min(radius, (x1 - x0) / 2, (y1 - y0) / 2)
        for y in range(max(0, int(y0 * scale)), min(edge, int(y1 * scale + 1))):
            py = (y + 0.5) / scale
            if not y0 <= py < y1:
                continue
            for x in range(max(0, int(x0 * scale)), min(edge, int(x1 * scale + 1))):
                px = (x + 0.5) / scale
                if not x0 <= px < x1:
                    continue
                cx = max(x0 + radius, min(x1 - radius, px))
                cy = max(y0 + radius, min(y1 - radius, py))
                if (px - cx) ** 2 + (py - cy) ** 2 <= radius ** 2:
                    canvas[y][x] = color

    rounded_rect(14, 5, 16, 11, 1, frame)
    rounded_rect(0, 0, 16, 16, 2, frame)
    rounded_rect(1, 1, 15, 15, 1, body)

    # Keep the number on a solid surface; charge is a separate two-pixel gauge.
    rounded_rect(2, 12, 14, 14, 0.5, 0xFF354155)
    if connected and pct:
        rounded_rect(2, 12, 2 + max(0.65, 12 * pct / 100), 14, 0.5, accent)

    text = str(pct) if connected else '?'
    glyphs = FONT_3x7 if text == '100' else FONT_6x7
    width = len(next(iter(glyphs.values()))[0])
    gap = 2 if text == '100' else 1
    text_width = len(text) * width + (len(text) - 1) * gap
    # Snap the first edge to a physical pixel; 16px digits stay crisp.
    start = math.floor(((16 - text_width) / 2) * size / 16) * 16 / size
    for index, character in enumerate(text):
        for y, glyph_row in enumerate((0, 1, 1, 2, 3, 4, 5, 5, 6)):
            row = glyphs[character][glyph_row]
            for x, value in enumerate(row):
                if value == '1':
                    left = start + index * (width + gap) + x
                    rounded_rect(left, 2 + y, left + 1, 3 + y, 0, white)

    if charging and connected:
        # A distinct lightning bolt replaces the terminal, away from the digits.
        rounded_rect(14, 3.5, 16, 12.5, 0.5, body)
        bolt = ('01', '01', '11', '11', '10', '10', '10')
        for y, row in enumerate(bolt):
            for x, value in enumerate(row):
                if value == '1':
                    rounded_rect(14 + x, 4 + y, 15 + x, 5 + y, 0, 0xFFFFD45C)

    pixels = []
    samples = supersample ** 2
    for y in range(size):
        for x in range(size):
            colors = [canvas[y * supersample + dy][x * supersample + dx]
                      for dy in range(supersample) for dx in range(supersample)]
            # Averaging transparent black yields premultiplied edge colors.
            channels = [sum((c >> shift) & 255 for c in colors) // samples
                        for shift in (24, 16, 8, 0)]
            pixels.append(sum(value << shift for value, shift in zip(channels, (24, 16, 8, 0))))
    return size, pixels


def _attach_default_desktop():
    """Привязывает текущий поток к интерактивному рабочему столу Default."""
    previous = user32.GetThreadDesktop(kernel32.GetCurrentThreadId())
    desktop = user32.OpenDesktopW("Default", 0, False, 0x0083)
    if desktop and not user32.SetThreadDesktop(desktop):
        user32.CloseDesktop(desktop)
        desktop = None
    return previous, desktop


def _icon_size():
    # Use the taskbar's DPI, including intermediate sizes such as 20 and 24px.
    taskbar = user32.FindWindowW("Shell_TrayWnd", None)
    if taskbar and hasattr(user32, "GetDpiForWindow"):
        dpi = user32.GetDpiForWindow(taskbar)
        if dpi:
            size = user32.GetSystemMetricsForDpi(49, dpi)
            if size:
                return max(16, min(64, size))
    return max(16, min(64, user32.GetSystemMetrics(49)))


def make_icon(pct, charging, connected=True, size=None):
    """Иконка-батарейка с крупными цифрами процента заряда внутри."""
    size, values = render_icon_pixels(pct, charging, connected, size or _icon_size())
    pixels = (ctypes.c_uint32 * len(values))(*values)
    info = BITMAPINFO()
    info.bmiHeader.biSize = ctypes.sizeof(BITMAPINFOHEADER)
    info.bmiHeader.biWidth = size
    info.bmiHeader.biHeight = -size
    info.bmiHeader.biPlanes = 1
    info.bmiHeader.biBitCount = 32
    bits = ctypes.c_void_p()
    bitmap = gdi32.CreateDIBSection(None, ctypes.byref(info), 0,
                                   ctypes.byref(bits), None, 0)
    if not bitmap or not bits.value:
        if bitmap:
            gdi32.DeleteObject(bitmap)
        raise ctypes.WinError(ctypes.get_last_error())
    mask = None
    try:
        ctypes.memmove(bits, pixels, size * size * 4)
        # A monochrome bitmap scanline is aligned to a WORD, not a byte.
        stride = ((size + 15) // 16) * 2
        mask_bits = ctypes.create_string_buffer(stride * size)
        for y in range(size):
            for x in range(size):
                if values[y * size + x] >> 24 == 0:
                    index = y * stride + x // 8
                    mask_bits[index] = bytes([mask_bits.raw[index] | (0x80 >> (x % 8))])
        mask = gdi32.CreateBitmap(size, size, 1, 1, mask_bits)
        if not mask:
            raise ctypes.WinError(ctypes.get_last_error())
        icon = user32.CreateIconIndirect(ctypes.byref(ICONINFO(True, 0, 0, mask, bitmap)))
        if not icon:
            raise ctypes.WinError(ctypes.get_last_error())
        return icon
    finally:
        if mask:
            gdi32.DeleteObject(mask)
        gdi32.DeleteObject(bitmap)


def _apply(icon, text, state):
    nid = state["nid"]
    nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
    nid.hIcon = icon
    nid.szTip = text[:127]
    delivered = bool(shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid)))
    if not delivered:
        delivered = bool(shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid)))
    if state["icon"]:
        user32.DestroyIcon(state["icon"])
    state["icon"] = icon
    state["text"] = text
    return delivered


def _description(name, reading):
    if reading is None:
        return name + tr(" · offline or asleep", " · нет связи или спит")
    text = f"{name} · {reading.percent}% · {reading.link}"
    if reading.charging:
        text += tr(" · charging", " · заряжается")
    elif reading.charging is False:
        text += tr(" · not charging", " · не заряжается")
    return text


def _notify_low(state, pct, critical):
    # Use a separate NIF_INFO packet so future icon refreshes cannot repeat a balloon.
    nid = NOTIFYICONDATAW()
    nid.cbSize = ctypes.sizeof(nid)
    nid.hWnd = state["nid"].hWnd
    nid.uID = state["nid"].uID
    nid.uFlags = NIF_INFO
    nid.dwInfoFlags = NIIF_WARNING | NIIF_RESPECT_QUIET_TIME
    nid.szInfoTitle = (tr("Battery critical", "Критически низкий заряд") if critical
                       else tr("Low battery", "Низкий заряд"))
    nid.szInfo = f"{state['label']} — {pct}%"
    return bool(shell32.Shell_NotifyIconW(NIM_MODIFY, ctypes.byref(nid)))


def _check_alert(state):
    if not _state.get("alerts", True) or state["result"] is None:
        return
    pct, charging = state["result"].percent, state["result"].charging
    if pct >= RESET_PERCENT:
        state["alert_level"] = 0
    if charging or pct > LOW_PERCENT:
        return
    level = 2 if pct <= CRITICAL_PERCENT else 1
    if level > state.get("alert_level", 0) and _notify_low(state, pct, level == 2):
        state["alert_level"] = level


def _render_current(state):
    reading = state["result"]
    text = _description(state["label"], reading)
    if reading is None:
        if state["last_good"] is not None:
            text += tr(" · last seen ", " · было ") + f"{state['last_good']}% ({state['last_seen']})"
        pct, charging = 0, False
    else:
        pct, charging = reading.percent, reading.charging
    key = (pct, charging, reading is not None, _icon_size(), text)
    if state["icon_key"] != key:
        icon = make_icon(pct, charging, reading is not None, size=key[3])
        state["icon_key"] = key if _apply(icon, text, state) else None


def _new_state(name):
    used = {s["nid"].uID for s in _device_states()}
    nid = NOTIFYICONDATAW()
    nid.cbSize = ctypes.sizeof(nid)
    nid.hWnd = _state["hwnd"]
    nid.uID = next(i for i in range(1, len(used) + 2) if i not in used)
    nid.uCallbackMessage = WM_TRAY
    last, seen, level = _history.get(name, (None, None, 0))
    return {"label": name, "nid": nid, "icon": None, "icon_key": None,
            "result": None, "last_good": last, "last_seen": seen, "alert_level": level}


def _sync(result):
    # Keep the last reading visible while all mice sleep. A new model replaces the placeholder.
    if not result:
        result = dict.fromkeys(_icons or ["Razer Mouse Battery"])
    for name in set(_icons) - set(result):
        old = _icons.pop(name)
        _history[name] = (old["last_good"], old["last_seen"], old["alert_level"])
        shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(old["nid"]))
        if old["icon"]:
            user32.DestroyIcon(old["icon"])
    for name, value in result.items():
        if name not in _icons:
            _icons[name] = _new_state(name)
        state = _icons[name]
        state["result"] = value
        if value is not None:
            state["last_good"] = value.percent
            state["last_seen"] = time.strftime("%H:%M:%S")
        _render_current(state)
        _check_alert(state)
    if _dashboard:
        _dashboard.request_draw()


def _accept_result(hwnd):
    try:
        result = _results.get_nowait()
    except queue.Empty:
        return
    user32.KillTimer(hwnd, POLL_TIMER_ID)
    _state["polling"] = False
    _state["updated"] = time.strftime("%H:%M:%S")
    _sync(result)


def _refresh():
    # Only one HID poll can run at a time; all tray changes stay on the UI thread.
    if _state["closing"]:
        return
    hwnd = _state["hwnd"]
    if _state["polling"]:
        _accept_result(hwnd)
        return
    _state["polling"] = True
    _state["error"] = None
    if _dashboard:
        _dashboard.request_draw()

    def poll():
        try:
            result = read_devices()
        except Exception as error:
            print(f"Ошибка опроса HID: {error}", file=sys.stderr)
            result = {}
        if not _state["closing"]:
            _results.put(result)
            # The UI also drains the queue on a timer if PostMessageW fails.
            user32.PostMessageW(hwnd, WM_BATTERY_READY, 0, 0)

    try:
        worker = threading.Thread(target=poll, name="RazerMouseBattery-HID", daemon=True)
        worker.start()
    except RuntimeError as error:
        _state["polling"] = False
        _state["error"] = tr("Could not start refresh", "Не удалось запустить обновление")
        print(f"Ошибка запуска опроса: {error}", file=sys.stderr)
        return
    _state["worker"] = worker
    user32.SetTimer(hwnd, POLL_TIMER_ID, 500, None)


def _set_preference(key, value):
    global _language
    _state["error"] = None
    if key == "interval":
        if not user32.SetTimer(_state["hwnd"], TIMER_ID, int(value * 1000), None):
            _state["error"] = tr("Could not change interval", "Не удалось изменить интервал")
            if _dashboard:
                _dashboard.request_draw()
            return
    _state[key] = value
    if key == "language":
        _language = value
        for item in _device_states():
            _render_current(item)
    try:
        preferences.save(key, value)
    except OSError:
        _state["error"] = tr("Settings apply until exit", "Настройки действуют до выхода")
    if _dashboard:
        _dashboard.request_draw()


def _show_dashboard(tray_id=None):
    if _dashboard:
        selected = next((s["label"] for s in _device_states()
                         if s["nid"].uID == tray_id), None)
        _dashboard.request_open(selected)
    _refresh()


def _menu():
    menu = user32.CreatePopupMenu()
    for state in _device_states():
        current_status = state.get("text") or state["label"]
        user32.AppendMenuW(menu, 0x0001, 0, current_status)  # MF_GRAYED
    user32.AppendMenuW(menu, 0x0800, 0, "")               # MF_SEPARATOR
    user32.AppendMenuW(menu, 0x0000, 4, tr("Open window", "Открыть окно"))
    user32.AppendMenuW(menu, 0x0000, 1, tr("Refresh", "Обновить"))
    user32.AppendMenuW(menu, 8 if _state["alerts"] else 0, 3, tr("Low battery alerts", "Уведомления о заряде"))
    user32.AppendMenuW(menu, 0x0000, 2, tr("Quit", "Выход"))
    point = w.POINT()
    user32.GetCursorPos(ctypes.byref(point))
    user32.SetForegroundWindow(_state["hwnd"])
    choice = user32.TrackPopupMenu(menu, 0x0102, point.x, point.y, 0,  # RETURNCMD|RIGHTBUTTON
                                   _state["hwnd"], None)
    user32.DestroyMenu(menu)
    if choice == 1:
        _refresh()
    elif choice == 3:
        _set_preference("alerts", not _state["alerts"])
    elif choice == 4:
        _show_dashboard()
    elif choice == 2:
        user32.DestroyWindow(_state["hwnd"])


def _wnd_proc(hwnd, msg, wparam, lparam):
    global WM_TASKBARCREATED
    if msg == WM_BATTERY_READY or (msg == WM_TIMER and wparam == POLL_TIMER_ID):
        _accept_result(hwnd)
        return 0
    if msg in (WM_SETTINGCHANGE, WM_DISPLAYCHANGE):
        for state in _device_states():
            if state["nid"] is not None:
                _render_current(state)
        return 0
    if msg == 0x0219 and wparam == 7 and _state["hwnd"]:  # WM_DEVICECHANGE, DBT_DEVNODES_CHANGED
        _refresh()
        return 1
    if msg == WM_POWERBROADCAST and wparam in (7, 18):
        _refresh()
        return 1
    if WM_TASKBARCREATED and msg == WM_TASKBARCREATED:
        # Проводник перезапустился — пересоздаём иконку в трее
        for state in _device_states():
            nid = state.get("nid")
            if nid:
                nid.uFlags = NIF_MESSAGE | NIF_ICON | NIF_TIP
                shell32.Shell_NotifyIconW(NIM_ADD, ctypes.byref(nid))
                state["icon_key"] = None
        _refresh()
        return 0
    if msg == WM_TRAY:
        if lparam == WM_LBUTTONUP:
            _show_dashboard(wparam)
        elif lparam == WM_RBUTTONUP:
            _menu()
        return 0
    if msg == WM_COMMAND:
        if wparam == 1:
            _refresh()
        elif wparam == 2:
            user32.DestroyWindow(hwnd)
        elif wparam == 4:
            _show_dashboard()
        return 0
    if msg == WM_TIMER and wparam == TIMER_ID:
        _refresh()
        return 0
    if msg == WM_DESTROY:
        _state["closing"] = True
        _state["destroyed"] = True
        user32.KillTimer(hwnd, TIMER_ID)
        user32.KillTimer(hwnd, POLL_TIMER_ID)
        for state in _device_states():
            nid = state.get("nid")
            if nid:
                shell32.Shell_NotifyIconW(NIM_DELETE, ctypes.byref(nid))
        if not _dashboard:
            user32.PostQuitMessage(0)
        return 0
    return user32.DefWindowProcW(hwnd, msg, wparam, lparam)


def run_tray(interval, alerts=True, start_hidden=False):
    global _wndproc, WM_TASKBARCREATED, _dashboard

    if hasattr(user32, "SetThreadDpiAwarenessContext"):
        user32.SetThreadDpiAwarenessContext(HANDLE(-4))
    previous_desktop, desktop = _attach_default_desktop()
    instance = kernel32.GetModuleHandleW(None)
    mutex = None
    hwnd = None
    registered = False
    try:
        # A second launch opens the existing window unless --tray was requested.
        mutex = kernel32.CreateMutexW(None, False, "Local\\RazerMouseBatteryTrayMutex")
        error = ctypes.get_last_error()
        if not mutex:
            raise ctypes.WinError(error)
        if error == 183:  # ERROR_ALREADY_EXISTS
            existing_hwnd = user32.FindWindowW("RazerMouseBatteryTray", "Razer Mouse Battery")
            if existing_hwnd:
                user32.PostMessageW(existing_hwnd, WM_COMMAND, 1 if start_hidden else 4, 0)
            return

        _state["interval"] = interval
        _state["alerts"] = alerts
        _state["language"] = _language
        _wndproc = WNDPROC(_wnd_proc)
        WM_TASKBARCREATED = user32.RegisterWindowMessageW("TaskbarCreated")
        wc = WNDCLASSW()
        wc.lpfnWndProc = ctypes.cast(_wndproc, ctypes.c_void_p)
        wc.hInstance = instance
        wc.lpszClassName = "RazerMouseBatteryTray"
        if not user32.RegisterClassW(ctypes.byref(wc)):
            raise ctypes.WinError(ctypes.get_last_error())
        registered = True
        hwnd = user32.CreateWindowExW(0, wc.lpszClassName, "Razer Mouse Battery", 0,
                                      0, 0, 0, 0, None, None, instance, None)
        if not hwnd:
            raise ctypes.WinError(ctypes.get_last_error())
        _state["hwnd"] = hwnd

        from dashboard import Dashboard
        _dashboard = Dashboard(_state, _device_states, tr, _refresh, _set_preference)
        _sync({})
        _refresh()
        if not user32.SetTimer(hwnd, TIMER_ID, int(interval * 1000), None):
            raise ctypes.WinError(ctypes.get_last_error())
        if not start_hidden:
            _dashboard.show()
        # Tk's Windows event loop also dispatches the tray window and native timers.
        _dashboard.root.mainloop()
    except Exception as error:
        user32.MessageBoxW(None, str(error), "Razer Mouse Battery", 0x10)
        return 1
    finally:
        _state["closing"] = True
        if hwnd and not _state.get("destroyed", False):
            user32.DestroyWindow(hwnd)
        if _dashboard:
            _dashboard.root.destroy()
            _dashboard = None
        for state in _device_states():
            if state["icon"]:
                user32.DestroyIcon(state["icon"])
                state["icon"] = None
        worker = _state.get("worker")
        if worker:
            worker.join(timeout=2)
        if registered:
            user32.UnregisterClassW("RazerMouseBatteryTray", instance)
        if mutex:
            kernel32.CloseHandle(mutex)
        if desktop and user32.SetThreadDesktop(previous_desktop):
            user32.CloseDesktop(desktop)



def _fix_stdout():
    """В exe без консоли stdout отсутствует: подключаемся к консоли родителя."""
    if sys.stdout is not None:
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
            sys.stderr.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass
        return
    if kernel32.AttachConsole(0xFFFFFFFF):  # ATTACH_PARENT_PROCESS
        try:
            sys.stdout = open("CONOUT$", "w", encoding="utf-8", buffering=1, errors="replace")
        except Exception:
            sys.stdout = open(os.devnull, "w")
    else:
        sys.stdout = open(os.devnull, "w")
    sys.stderr = sys.stdout


def _interval(value):
    try:
        seconds = float(value)
    except ValueError as error:
        raise argparse.ArgumentTypeError("expected seconds") from error
    if not math.isfinite(seconds) or not 5 <= seconds <= 86400:
        raise argparse.ArgumentTypeError("interval must be 5 to 86400 seconds")
    return seconds


def main():
    global _language
    _fix_stdout()
    prefs = preferences.load()
    parser = argparse.ArgumentParser(description="Razer Mouse Battery for Windows")
    modes = parser.add_mutually_exclusive_group()
    modes.add_argument("--selftest", action="store_true", help="check the protocol without touching hardware")
    modes.add_argument("--probe", action="store_true", help="print model and protocol diagnostics")
    modes.add_argument("--once", action="store_true", help="print current mouse readings")
    modes.add_argument("--list", action="store_true", help="list model profiles")
    parser.add_argument("--lang", choices=("en", "ru"), default=prefs.get("language", _language))
    parser.add_argument("--interval", type=_interval, default=prefs.get("interval", 60), help="poll interval, 5 to 86400 seconds")
    parser.add_argument("--tray", action="store_true", help="start with the dashboard hidden")
    parser.add_argument("--no-alerts", action="store_true", help="start with alerts disabled")
    parser.add_argument("--version", action="version", version=VERSION)
    args = parser.parse_args()
    _language = args.lang
    if args.selftest:
        for tid in (0x1F, 0x3F, 0xFF):
            packet = battery._report(battery.CMD_BATTERY, tid)
            if packet[88] != 0x85 or not battery.valid_reply(packet, battery.CMD_BATTERY, tid):
                return 1
        if sum(1 for m in MODELS for _ in m.links) != len(BY_PID):
            return 1
        print("selftest ok")
        return 0
    if args.list:
        for model in MODELS:
            print(model.name, " / ".join(f"{pid:04X} {link}" for pid, link in model.links))
        return 0
    if args.once or args.probe:
        readings = read_devices(print if args.probe else None)
        for name, value in readings.items():
            print(_description(name, value))
        if not readings:
            print(tr("No compatible Razer mouse found.", "Совместимая мышь Razer не найдена."))
        return 0 if any(readings.values()) else 1
    return run_tray(args.interval, alerts=prefs.get("alerts", True) and not args.no_alerts,
                    start_hidden=args.tray)


if __name__ == "__main__":
    sys.exit(main())
