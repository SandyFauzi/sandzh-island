"""Windows integration. No hooks injected into Explorer or other apps."""
import ctypes as C
from ctypes import wintypes as W
import os
from pathlib import Path
import subprocess
import uuid
import winreg

user32 = C.WinDLL("user32", use_last_error=True)
user32.GetForegroundWindow.restype = W.HWND
user32.GetWindowRect.argtypes = [W.HWND, C.POINTER(W.RECT)]
user32.GetClassNameW.argtypes = [W.HWND, W.LPWSTR, C.c_int]
user32.GetWindowThreadProcessId.argtypes = [W.HWND, C.POINTER(W.DWORD)]
user32.MonitorFromWindow.argtypes = [W.HWND, W.DWORD]
user32.MonitorFromWindow.restype = W.HMONITOR
user32.MonitorFromPoint.argtypes = [W.POINT, W.DWORD]
user32.MonitorFromPoint.restype = W.HMONITOR
user32.RegisterHotKey.argtypes = [W.HWND, C.c_int, W.UINT, W.UINT]
user32.UnregisterHotKey.argtypes = [W.HWND, C.c_int]


class MonitorInfo(C.Structure):
    _fields_ = [("size", W.DWORD), ("monitor", W.RECT), ("work", W.RECT), ("flags", W.DWORD)]


user32.GetMonitorInfoW.argtypes = [W.HMONITOR, C.POINTER(MonitorInfo)]


def fullscreen_on(target_monitor):
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        return False
    pid = W.DWORD()
    user32.GetWindowThreadProcessId(hwnd, C.byref(pid))
    if pid.value == os.getpid():
        return False
    name = C.create_unicode_buffer(128)
    user32.GetClassNameW(hwnd, name, len(name))
    if name.value in ("Progman", "WorkerW", "Shell_TrayWnd"):
        return False
    monitor = user32.MonitorFromWindow(hwnd, 2)
    if monitor != target_monitor:
        return False
    info = MonitorInfo()
    info.size = C.sizeof(info)
    rect = W.RECT()
    if not user32.GetMonitorInfoW(monitor, C.byref(info)) or not user32.GetWindowRect(hwnd, C.byref(rect)):
        return False
    m = info.monitor
    return rect.left <= m.left and rect.top <= m.top and rect.right >= m.right and rect.bottom >= m.bottom


def native_monitor(hwnd):
    return user32.MonitorFromWindow(int(hwnd), 2)


def window_size(hwnd):
    bounds = W.RECT()
    if user32.GetWindowRect(int(hwnd), C.byref(bounds)):
        return bounds.right - bounds.left, bounds.bottom - bounds.top
    return 0, 0


def animations_enabled():
    enabled = W.BOOL(True)
    user32.SystemParametersInfoW(0x1042, 0, C.byref(enabled), 0)
    return bool(enabled.value)


def focus_key_down():
    """Is Tab or an arrow key held down, the keys that move the focus?"""
    return any(user32.GetKeyState(key) & 0x8000 for key in (0x09, 0x25, 0x26, 0x27, 0x28))


def media_key(key):
    user32.keybd_event(key, 0, 0, 0)
    user32.keybd_event(key, 0, 2, 0)


def startup_command(executable, source=None):
    args = [str(executable)] + ([str(source)] if source else [])
    return subprocess.list2cmdline(args)


def startup_enabled():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as key:
            return bool(winreg.QueryValueEx(key, "SandIsland")[0])
    except OSError:
        return False


def set_startup(enabled, command):
    with winreg.CreateKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Run") as key:
        if enabled:
            winreg.SetValueEx(key, "SandIsland", 0, winreg.REG_SZ, command)
        else:
            try:
                winreg.DeleteValue(key, "SandIsland")
            except FileNotFoundError:
                pass


class GUID(C.Structure):
    _fields_ = [("data", C.c_ubyte * 16)]

    @classmethod
    def parse(cls, value):
        return cls((C.c_ubyte * 16).from_buffer_copy(uuid.UUID(value).bytes_le))


def com_call(ptr, index, restype, argtypes, *args):
    table = C.cast(ptr, C.POINTER(C.POINTER(C.c_void_p))).contents
    return C.WINFUNCTYPE(restype, C.c_void_p, *argtypes)(table[index])(ptr, *args)


class Volume:
    def __init__(self):
        self.ptr = None
        self.meter = None
        ole = C.OleDLL("ole32")
        ole.CoInitialize(None)
        enum = C.c_void_p()
        device = C.c_void_p()
        endpoint = C.c_void_p()
        try:
            ole.CoCreateInstance(C.byref(GUID.parse("bcde0395-e52f-467c-8e3d-c4579291692e")), None, 1,
                                 C.byref(GUID.parse("a95664d2-9614-4f35-a746-de8db63617e6")), C.byref(enum))
            hr = com_call(enum, 4, C.c_long, [C.c_int, C.c_int, C.POINTER(C.c_void_p)], 0, 1, C.byref(device))
            if hr < 0:
                return
            hr = com_call(device, 3, C.c_long, [C.POINTER(GUID), W.DWORD, C.c_void_p, C.POINTER(C.c_void_p)],
                          C.byref(GUID.parse("5cdf2c82-841e-4546-9722-0cf74078229a")), 23, None, C.byref(endpoint))
            if hr >= 0:
                self.ptr = endpoint
            meter = C.c_void_p()
            hr = com_call(device, 3, C.c_long, [C.POINTER(GUID), W.DWORD, C.c_void_p, C.POINTER(C.c_void_p)],
                          C.byref(GUID.parse("c02216f6-8c67-4b5b-9d00-d008e73e0064")), 23, None, C.byref(meter))
            if hr >= 0:
                self.meter = meter
        except (OSError, ValueError):
            pass
        finally:
            for ptr in (device, enum):
                if ptr:
                    com_call(ptr, 2, W.ULONG, [])

    def read(self):
        if not self.ptr:
            return None
        level, mute = C.c_float(), W.BOOL()
        hr = com_call(self.ptr, 9, C.c_long, [C.POINTER(C.c_float)], C.byref(level))
        hr2 = com_call(self.ptr, 15, C.c_long, [C.POINTER(W.BOOL)], C.byref(mute))
        if hr < 0 or hr2 < 0:
            self.close()
            return None
        return round(level.value * 100), bool(mute.value)

    def level(self):
        """How loud Windows plays right now, 0 to 1."""
        if not self.meter:
            return 0.0
        peak = C.c_float()
        if com_call(self.meter, 3, C.c_long, [C.POINTER(C.c_float)], C.byref(peak)) < 0:
            return 0.0
        return max(0.0, min(1.0, peak.value))

    def set(self, value):
        if self.ptr:
            com_call(self.ptr, 7, C.c_long, [C.c_float, C.c_void_p], max(0, min(100, value)) / 100, None)

    def close(self):
        for pointer in (self.ptr, self.meter):
            if pointer:
                com_call(pointer, 2, W.ULONG, [])
        self.ptr = None
        self.meter = None


def downloads_folder():
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Explorer\User Shell Folders") as key:
            return Path(os.path.expandvars(winreg.QueryValueEx(key, "{374DE290-123F-4565-9164-39C4925E467B}")[0]))
    except OSError:
        return Path.home() / "Downloads"


class AccentPolicy(C.Structure):
    _fields_ = [("state", C.c_int), ("flags", C.c_int), ("color", W.DWORD), ("animation", C.c_int)]


class CompositionData(C.Structure):
    _fields_ = [("attribute", C.c_int), ("data", C.c_void_p), ("size", C.c_size_t)]


def glass_effect(hwnd, enabled):
    """Windows 10 compositor blur; no screenshot loop or software blur."""
    try:
        apply = user32.SetWindowCompositionAttribute
        apply.argtypes = [W.HWND, C.POINTER(CompositionData)]
        apply.restype = W.BOOL
        policy = AccentPolicy(3 if enabled else 0, 2, 0, 0)
        data = CompositionData(19, C.cast(C.pointer(policy), C.c_void_p), C.sizeof(policy))
        return bool(apply(int(hwnd), C.byref(data)))
    except (AttributeError, OSError):
        return False


def _set_region(hwnd, region):
    user32.SetWindowRgn.argtypes = [W.HWND, W.HRGN, W.BOOL]
    return bool(user32.SetWindowRgn(int(hwnd), region, True))


def round_window(hwnd, shapes, ratio=1.0):
    """Cuts the window to round shapes, each (x, y, width, height, radius).
    Only the blur of Windows needs this."""
    gdi = C.WinDLL("gdi32")
    gdi.CreateRoundRectRgn.argtypes = [C.c_int] * 6
    gdi.CreateRoundRectRgn.restype = W.HRGN
    gdi.CombineRgn.argtypes = [W.HRGN, W.HRGN, W.HRGN, C.c_int]
    gdi.DeleteObject.argtypes = [W.HGDIOBJ]
    whole = None
    for x, y, width, height, radius in shapes:
        corner = round(2 * radius * ratio)
        part = gdi.CreateRoundRectRgn(round(x * ratio), round(y * ratio), round((x + width) * ratio) + 1,
                                      round((y + height) * ratio) + 1, corner, corner)
        if whole is None:
            whole = part
        else:
            gdi.CombineRgn(whole, whole, part, 2)
            gdi.DeleteObject(part)
    if whole is not None and not _set_region(hwnd, whole):
        gdi.DeleteObject(whole)


def free_window(hwnd):
    """Takes the cut away again."""
    _set_region(hwnd, None)


def place_below(hwnd, above):
    """Puts one window right behind another, without moving or activating it."""
    user32.SetWindowPos.argtypes = [W.HWND, W.HWND, C.c_int, C.c_int, C.c_int, C.c_int, W.UINT]
    no_size_no_move_no_activate = 0x0001 | 0x0002 | 0x0010
    user32.SetWindowPos(int(hwnd), int(above), 0, 0, 0, 0, no_size_no_move_no_activate)
