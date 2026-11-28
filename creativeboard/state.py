"""Shared application state: persistent settings and the active tool settings."""
from __future__ import annotations

import os
import sys

from PySide6.QtCore import QObject, QPoint, QSettings, Signal
from PySide6.QtGui import QColor

from . import APP_NAME

TOOLS = ("select", "pen", "highlighter", "eraser", "line", "arrow", "rect", "ellipse",
         "triangle", "diamond", "text", "laser", "hand")
SHAPE_TOOLS = ("line", "arrow", "rect", "ellipse", "triangle", "diamond")
FILLABLE = ("rect", "ellipse", "triangle", "diamond")

PALETTE = ["#E53935", "#FB8C00", "#FDD835", "#43A047", "#00ACC1", "#1E88E5", "#8E24AA",
           "#EC407A", "#FFFFFF", "#9E9E9E", "#424242", "#000000"]


def config_dir() -> str:
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    else:
        base = os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config")
    return os.path.join(base, APP_NAME)


class AppSettings:
    """Thin typed wrapper around QSettings (INI file, portable path)."""

    def __init__(self, path: str | None = None):
        if path is None:
            os.makedirs(config_dir(), exist_ok=True)
            path = os.path.join(config_dir(), "settings.ini")
        self.path = path
        self._s = QSettings(path, QSettings.Format.IniFormat)

    def get(self, key: str, default=None):
        return self._s.value(key, default)

    def get_int(self, key: str, default: int = 0) -> int:
        try:
            return int(self._s.value(key, default))
        except (TypeError, ValueError):
            return default

    def get_bool(self, key: str, default: bool = False) -> bool:
        v = self._s.value(key, default)
        if isinstance(v, str):
            return v.lower() in ("1", "true", "yes")
        return bool(v)

    def get_float(self, key: str, default: float = 0.0) -> float:
        try:
            return float(self._s.value(key, default))
        except (TypeError, ValueError):
            return default

    def set(self, key: str, value) -> None:
        self._s.setValue(key, value)

    def get_point(self, key: str) -> QPoint | None:
        v = self._s.value(key)
        if isinstance(v, QPoint):
            return v
        if isinstance(v, str) and "," in v:
            try:
                x, y = v.split(",")
                return QPoint(int(x), int(y))
            except ValueError:
                return None
        return None

    def set_point(self, key: str, p: QPoint) -> None:
        self._s.setValue(key, f"{p.x()},{p.y()}")

    def get_list(self, key: str) -> list[str]:
        v = self._s.value(key, [])
        if v is None or v == "":
            return []
        return [v] if isinstance(v, str) else list(v)

    def sync(self) -> None:
        self._s.sync()

    def reset(self) -> None:
        """Clear all stored settings (replaces direct _s.clear() access)."""
        self._s.clear()


class ToolSettings(QObject):
    """What the user is currently drawing with.

    Width, colour and opacity are remembered per *category* so that switching
    from highlighter to pen restores the pen's own colour and size.
    """

    changed = Signal(str)  # name of the property that changed
    tool_changed = Signal(str)

    DEFAULT_COLOR = {"ink": "#E53935", "highlighter": "#FDD835", "laser": "#FF1744"}
    DEFAULT_WIDTH = {"ink": 4.0, "highlighter": 20.0, "eraser": 24.0, "text": 32.0, "laser": 14.0}
    DEFAULT_OPACITY = {"ink": 1.0, "highlighter": 0.4}

    def __init__(self, settings: AppSettings | None = None, parent=None):
        super().__init__(parent)
        self._settings = settings
        self._tool = "pen"
        self._colors = {k: QColor(v).name(QColor.NameFormat.HexRgb) for k, v in self.DEFAULT_COLOR.items()}
        self._widths = dict(self.DEFAULT_WIDTH)
        self._opacity = dict(self.DEFAULT_OPACITY)
        self.fill_mode = "none"   # none | tint | solid
        self.bold = False
        self.italic = False
        self.eraser_whole_objects = False
        self.recent_colors: list[str] = []
        if settings is not None:
            self._load()

    # -- categories ------------------------------------------------------ #
    @staticmethod
    def category(tool: str) -> str:
        if tool == "highlighter":
            return "highlighter"
        if tool == "laser":
            return "laser"
        return "ink"

    @staticmethod
    def width_category(tool: str) -> str:
        if tool in ("eraser", "text", "highlighter", "laser"):
            return tool
        return "ink"

    @property
    def tool(self) -> str:
        return self._tool

    @tool.setter
    def tool(self, name: str) -> None:
        if name not in TOOLS:
            raise ValueError(f"unknown tool {name!r}")
        if name != self._tool:
            self._tool = name
            self.tool_changed.emit(name)
            self.changed.emit("tool")

    @property
    def color(self) -> str:
        return self._colors[self.category(self._tool)]

    @color.setter
    def color(self, value: str) -> None:
        value = QColor(value).name(QColor.NameFormat.HexRgb)
        self._colors[self.category(self._tool)] = value
        if value.upper() not in [c.upper() for c in PALETTE]:
            self.recent_colors = [value] + [c for c in self.recent_colors if c != value][:5]
        self.changed.emit("color")

    @property
    def width(self) -> float:
        return self._widths[self.width_category(self._tool)]

    @width.setter
    def width(self, value: float) -> None:
        self._widths[self.width_category(self._tool)] = max(1.0, min(float(value), 200.0))
        self.changed.emit("width")

    @property
    def opacity(self) -> float:
        return self._opacity.get(self.category(self._tool), 1.0)

    @opacity.setter
    def opacity(self, value: float) -> None:
        self._opacity[self.category(self._tool)] = max(0.05, min(float(value), 1.0))
        self.changed.emit("opacity")

    def width_for(self, tool: str) -> float:
        return self._widths[self.width_category(tool)]

    def color_for(self, tool: str) -> str:
        return self._colors[self.category(tool)]

    def opacity_for(self, tool: str) -> float:
        return self._opacity.get(self.category(tool), 1.0)

    @property
    def fill(self) -> bool:
        return self.fill_mode != "none"

    def set_fill_mode(self, mode: str) -> None:
        if mode not in ("none", "tint", "solid"):
            raise ValueError(mode)
        self.fill_mode = mode
        self.changed.emit("fill")

    def cycle_fill(self) -> str:
        order = ["none", "tint", "solid"]
        self.set_fill_mode(order[(order.index(self.fill_mode) + 1) % 3])
        return self.fill_mode

    def fill_color(self, color: str | None = None) -> str | None:
        """Fill colour (possibly translucent) for the current fill mode."""
        if self.fill_mode == "none":
            return None
        c = QColor(color or self.color_for("rect"))
        if self.fill_mode == "tint":
            c.setAlphaF(0.30)
        return c.name(QColor.NameFormat.HexArgb) if c.alpha() < 255 else c.name(QColor.NameFormat.HexRgb)

    def set_bold(self, on: bool) -> None:
        self.bold = bool(on)
        self.changed.emit("bold")

    def set_italic(self, on: bool) -> None:
        self.italic = bool(on)
        self.changed.emit("italic")

    def set_eraser_whole(self, on: bool) -> None:
        self.eraser_whole_objects = bool(on)
        self.changed.emit("eraser")

    @property
    def is_drawing_tool(self) -> bool:
        return self._tool not in ("select", "hand")

    # -- persistence ------------------------------------------------------ #
    def _load(self) -> None:
        s = self._settings
        for cat in self._colors:
            c = s.get(f"tools/color_{cat}")
            if c and QColor(str(c)).isValid():
                self._colors[cat] = QColor(str(c)).name(QColor.NameFormat.HexRgb)
        for cat in self._widths:
            self._widths[cat] = max(1.0, min(s.get_float(f"tools/width_{cat}", self._widths[cat]), 200.0))
        for cat in self._opacity:
            self._opacity[cat] = max(0.05, min(s.get_float(f"tools/opacity_{cat}", self._opacity[cat]), 1.0))
        t = s.get("tools/current", "pen")
        self._tool = t if t in TOOLS else "pen"
        fm = s.get("tools/fill_mode", "none")
        self.fill_mode = fm if fm in ("none", "tint", "solid") else "none"
        self.bold = s.get_bool("tools/bold", False)
        self.italic = s.get_bool("tools/italic", False)
        self.recent_colors = [c for c in s.get_list("tools/recent") if QColor(c).isValid()][:6]

    def save(self) -> None:
        s = self._settings
        if s is None:
            return
        for cat, v in self._colors.items():
            s.set(f"tools/color_{cat}", v)
        for cat, v in self._widths.items():
            s.set(f"tools/width_{cat}", v)
        for cat, v in self._opacity.items():
            s.set(f"tools/opacity_{cat}", v)
        s.set("tools/current", self._tool)
        s.set("tools/fill_mode", self.fill_mode)
        s.set("tools/bold", self.bold)
        s.set("tools/italic", self.italic)
        s.set("tools/recent", self.recent_colors)
        s.sync()
