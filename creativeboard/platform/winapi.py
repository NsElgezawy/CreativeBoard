"""Thin, safe wrappers around the few Win32 calls CreativeBoard needs.

Every function degrades to a no-op (or a Qt fallback) on other platforms or on
failure, so the rest of the app never has to care.
"""
from __future__ import annotations

import sys

from PySide6.QtCore import QAbstractNativeEventFilter, Qt

IS_WINDOWS = sys.platform == "win32"

GWL_EXSTYLE = -20
WS_EX_TRANSPARENT = 0x00000020
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_LAYERED = 0x00080000
WS_EX_NOACTIVATE = 0x08000000
WM_HOTKEY = 0x0312

MOD_ALT, MOD_CONTROL, MOD_SHIFT, MOD_WIN, MOD_NOREPEAT = 0x1, 0x2, 0x4, 0x8, 0x4000

_user32 = None
if IS_WINDOWS:
    try:
        import ctypes
        from ctypes import wintypes
        _user32 = ctypes.windll.user32
        _user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
        _user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
        _user32.SetWindowLongPtrW.restype = ctypes.c_ssize_t
        _user32.SetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int, ctypes.c_ssize_t]
        _user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
        _user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
        _user32.GetForegroundWindow.restype = wintypes.HWND
        _user32.SetForegroundWindow.argtypes = [wintypes.HWND]
    except Exception:  # pragma: no cover
        _user32 = None


def _hwnd(widget) -> int:
    return int(widget.winId())


def _set_exstyle(widget, add: int = 0, remove: int = 0) -> bool:
    if _user32 is None:
        return False
    try:
        hwnd = _hwnd(widget)
        style = _user32.GetWindowLongPtrW(hwnd, GWL_EXSTYLE)
        _user32.SetWindowLongPtrW(hwnd, GWL_EXSTYLE, (style | add) & ~remove)
        return True
    except Exception:  # pragma: no cover
        return False


def set_click_through(widget, enabled: bool) -> None:
    """Let mouse input fall through *widget* to whatever is underneath."""
    if IS_WINDOWS and _set_exstyle(widget, WS_EX_TRANSPARENT | WS_EX_LAYERED if enabled else 0,
                                   0 if enabled else WS_EX_TRANSPARENT):
        return
    # Fallback (non-Windows / failure): Qt flag; requires re-show to apply.
    visible = widget.isVisible()
    widget.setWindowFlag(Qt.WindowType.WindowTransparentForInput, enabled)
    if visible:
        widget.show()


def set_no_activate(widget, enabled: bool = True) -> None:
    """Clicks on the window never steal keyboard focus from other apps."""
    if IS_WINDOWS:
        _set_exstyle(widget, WS_EX_NOACTIVATE | WS_EX_TOOLWINDOW if enabled else 0,
                     0 if enabled else WS_EX_NOACTIVATE)


def get_foreground() -> int:
    if _user32 is None:
        return 0
    try:
        return int(_user32.GetForegroundWindow() or 0)
    except Exception:  # pragma: no cover
        return 0


def set_foreground(hwnd: int) -> None:
    if _user32 is not None and hwnd:
        try:
            _user32.SetForegroundWindow(hwnd)
        except Exception:  # pragma: no cover
            pass


def set_app_user_model_id(app_id: str = "CreativeBoard.App") -> None:
    """Gives the app its own taskbar identity / icon on Windows."""
    if IS_WINDOWS:
        try:
            import ctypes
            ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(app_id)
        except Exception:  # pragma: no cover
            pass


# --------------------------------------------------------------------------- #
# global hotkeys
# --------------------------------------------------------------------------- #
_NAMED_KEYS = {"SPACE": 0x20, "ESC": 0x1B, "ESCAPE": 0x1B, "TAB": 0x09, "ENTER": 0x0D,
               "DELETE": 0x2E, "DEL": 0x2E, "BACKSPACE": 0x08, "HOME": 0x24, "END": 0x23,
               "UP": 0x26, "DOWN": 0x28, "LEFT": 0x25, "RIGHT": 0x27}


def parse_hotkey(text: str) -> tuple[int, int]:
    """'Ctrl+Alt+D' -> (modifiers, virtual-key).  Raises ValueError when invalid."""
    parts = [p.strip().upper() for p in text.split("+") if p.strip()]
    if len(parts) < 2:
        raise ValueError("hotkey needs at least one modifier and a key")
    mods = 0
    for m in parts[:-1]:
        if m in ("CTRL", "CONTROL"):
            mods |= MOD_CONTROL
        elif m == "ALT":
            mods |= MOD_ALT
        elif m == "SHIFT":
            mods |= MOD_SHIFT
        elif m in ("WIN", "META", "SUPER"):
            mods |= MOD_WIN
        else:
            raise ValueError(f"unknown modifier {m!r}")
    if not mods:
        raise ValueError("hotkey needs a modifier")
    key = parts[-1]
    if key in _NAMED_KEYS:
        vk = _NAMED_KEYS[key]
    elif len(key) == 1 and (key.isalpha() or key.isdigit()):
        vk = ord(key)
    elif key.startswith("F") and key[1:].isdigit() and 1 <= int(key[1:]) <= 24:
        vk = 0x70 + int(key[1:]) - 1
    else:
        raise ValueError(f"unknown key {key!r}")
    return mods, vk


class HotkeyManager(QAbstractNativeEventFilter):
    """System-wide hotkeys via RegisterHotKey (works while the overlay is click-through)."""

    def __init__(self):
        super().__init__()
        self._callbacks: dict[int, callable] = {}
        self._names: dict[str, int] = {}
        self._next = 0xC000 - 0x4000 + 1  # app-defined ids: 0x0001-0xBFFF

    @property
    def supported(self) -> bool:
        return IS_WINDOWS and _user32 is not None

    def register(self, name: str, combo: str, callback) -> bool:
        if not self.supported:
            return False
        try:
            mods, vk = parse_hotkey(combo)
        except ValueError:
            return False
        hid = self._next
        self._next += 1
        if not _user32.RegisterHotKey(None, hid, mods | MOD_NOREPEAT, vk):
            return False      # already taken by another app
        self._callbacks[hid] = callback
        self._names[name] = hid
        return True

    def unregister_all(self) -> None:
        if self.supported:
            for hid in list(self._callbacks):
                _user32.UnregisterHotKey(None, hid)
        self._callbacks.clear()
        self._names.clear()

    def nativeEventFilter(self, event_type, message):  # pragma: no cover (Windows only)
        if IS_WINDOWS and event_type in (b"windows_generic_MSG", "windows_generic_MSG"):
            try:
                import ctypes
                from ctypes import wintypes
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == WM_HOTKEY:
                    cb = self._callbacks.get(int(msg.wParam))
                    if cb:
                        cb()
                        return True, 0
            except Exception:
                pass
        return False, 0
