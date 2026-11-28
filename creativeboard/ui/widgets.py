"""Reusable custom-painted widgets: icon buttons, colour popover, slider, toast."""
from __future__ import annotations

from PySide6.QtCore import QEasingCurve, QPointF, QPropertyAnimation, QRectF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QCursor, QFont, QPainter, QPen
from PySide6.QtWidgets import (QAbstractButton, QColorDialog, QFrame, QGridLayout, QLabel,
                               QVBoxLayout, QWidget, QApplication)

from . import theme
from .icons import draw_icon
from ..state import PALETTE


class IconButton(QAbstractButton):
    """Flat, modern icon button with hover / checked states."""

    doubleClicked = Signal()  # emitted on mouse double-click; does NOT re-fire the click toggle

    def __init__(self, icon: str, tip: str = "", size: int = 32, icon_scale: float = 0.62,
                 checkable: bool = False, parent=None, accent_checked: bool = True,
                 danger: bool = False):
        super().__init__(parent)
        self._icon = icon
        self._size = size
        self._scale = icon_scale
        self._accent_checked = accent_checked
        self._danger = danger
        self._hover = False
        self._dblclick_pending = False   # guard: suppress the automatic toggle on 2nd press
        self.setCheckable(checkable)
        self.setToolTip(tip)
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)

    def set_icon(self, name: str) -> None:
        self._icon = name
        self.update()

    def icon_name(self) -> str:
        return self._icon

    def sizeHint(self):
        return QSize(self._size, self._size)

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def mousePressEvent(self, e):
        """Suppress the press that is part of a double-click so checked state isn't toggled back."""
        if self._dblclick_pending:
            self._dblclick_pending = False
            e.accept()
            return
        super().mousePressEvent(e)

    def mouseDoubleClickEvent(self, e):
        """Emit doubleClicked without changing the checked state."""
        if e.button() == Qt.MouseButton.LeftButton:
            self._dblclick_pending = True  # will suppress the upcoming 2nd-press mousePressEvent
            self.doubleClicked.emit()
            e.accept()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        radius = min(10.0, r.width() / 2.6)
        enabled = self.isEnabled()
        if self.isChecked() and self._accent_checked:
            bg = QColor(theme.ACCENT)
            bg.setAlphaF(0.22 if not self.isDown() else 0.34)
            fg = QColor(theme.ACCENT_HOVER)
        else:
            bg = QColor(theme.BG_PRESSED if self.isDown() else theme.BG_HOVER)
            if not (self._hover or self.isDown()):
                bg.setAlpha(0)
            fg = QColor(theme.DANGER if (self._danger and self._hover) else theme.TEXT)
        if not enabled:
            fg = QColor(theme.TEXT_DIM)
            fg.setAlphaF(0.35)
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(bg)
        p.drawRoundedRect(r, radius, radius)
        s = r.width() * self._scale
        draw_icon(p, self._icon, QRectF(r.center().x() - s / 2, r.center().y() - s / 2, s, s), fg)


class ColorDot(QAbstractButton):
    """Shows the current colour as a ring; click opens the picker."""

    def __init__(self, color: str = "#E53935", size: int = 32, parent=None):
        super().__init__(parent)
        self._color = QColor(color)
        self._size = size
        self._hover = False
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setToolTip("Colour")

    def set_color(self, c: str) -> None:
        self._color = QColor(c)
        self.update()

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        c = r.center()
        if self._hover:
            hb = QColor(theme.BG_HOVER)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(hb)
            p.drawRoundedRect(r.adjusted(1, 1, -1, -1), 10, 10)
        rad = r.width() * 0.30
        p.setPen(QPen(QColor("#FFFFFF"), 1.6))
        p.setBrush(self._color)
        p.drawEllipse(c, rad, rad)
        ring = QColor(self._color)
        ring.setAlphaF(0.45)
        p.setPen(QPen(ring, 1.4))
        p.setBrush(Qt.BrushStyle.NoBrush)
        p.drawEllipse(c, rad + 3.2, rad + 3.2)


class Swatch(QAbstractButton):
    def __init__(self, color: str, size: int = 24, parent=None):
        super().__init__(parent)
        self.color = color
        self.setFixedSize(size, size)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setToolTip(color.upper())
        self.setCheckable(True)
        self._hover = False

    def enterEvent(self, e):
        self._hover = True
        self.update()

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect())
        c = r.center()
        rad = r.width() / 2 - 4
        if self._hover and not self.isChecked():
            rad += 1
        p.setPen(QPen(QColor(255, 255, 255, 60), 1))
        p.setBrush(QColor(self.color))
        p.drawEllipse(c, rad, rad)
        if self.isChecked():
            p.setPen(QPen(QColor(theme.ACCENT_HOVER), 2))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawEllipse(c, rad + 3, rad + 3)


class ColorPopover(QFrame):
    """Palette popup with recent colours and a 'custom' picker."""

    colorPicked = Signal(str)

    def __init__(self, parent=None):
        super().__init__(parent, Qt.WindowType.Popup | Qt.WindowType.FramelessWindowHint)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setObjectName("popover")
        self.setStyleSheet(f"""
            QFrame#popover {{ background: {theme.BG_RAISED}; border: 1px solid {theme.BORDER};
                              border-radius: 12px; }}""")
        self._grid_host = QGridLayout()
        self._grid_host.setSpacing(2)
        self._current = ""
        outer = QVBoxLayout(self)
        outer.setContentsMargins(10, 10, 10, 10)
        outer.setSpacing(8)
        outer.addLayout(self._grid_host)
        self._recent_label = QLabel("RECENT")
        self._recent_label.setObjectName("h")
        outer.addWidget(self._recent_label)
        self._recent_grid = QGridLayout()
        self._recent_grid.setSpacing(2)
        outer.addLayout(self._recent_grid)
        custom = IconButton("plus", "Custom colour…", size=28, icon_scale=0.6)
        custom.clicked.connect(self._custom)
        self._custom_btn = custom
        row = QGridLayout()
        row.setSpacing(2)
        lab = QLabel("Custom colour…")
        lab.setObjectName("dim")
        row.addWidget(custom, 0, 0)
        row.addWidget(lab, 0, 1)
        outer.addLayout(row)
        self._swatches: list[Swatch] = []
        self._build(PALETTE, [])

    def _build(self, palette, recent):
        for sw in self._swatches:
            sw.setParent(None)
            sw.deleteLater()
        self._swatches.clear()
        for i, col in enumerate(palette):
            sw = self._make_swatch(col)
            self._grid_host.addWidget(sw, i // 6, i % 6)
        for i, col in enumerate(recent):
            sw = self._make_swatch(col)
            self._recent_grid.addWidget(sw, 0, i)
        self._recent_label.setVisible(bool(recent))

    def _make_swatch(self, col):
        sw = Swatch(col, 30)
        sw.setChecked(col.lower() == self._current.lower())
        sw.clicked.connect(lambda _=False, c=col: self._pick(c))
        self._swatches.append(sw)
        return sw

    def _pick(self, c):
        self.colorPicked.emit(c)
        self.close()

    def _custom(self):
        self.hide()
        # Must be topmost, otherwise it opens *behind* the always-on-top drawing overlay.
        dlg = QColorDialog(QColor(self._current or "#FFFFFF"))
        dlg.setWindowTitle("Choose colour")
        dlg.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, True)
        if dlg.exec() and dlg.currentColor().isValid():
            self.colorPicked.emit(dlg.currentColor().name())

    def popup_at(self, widget: QWidget, current: str, recent: list[str]):
        self._current = current
        self._build(PALETTE, recent)
        self.adjustSize()
        screen = QApplication.screenAt(widget.mapToGlobal(widget.rect().center())) or QApplication.primaryScreen()
        geo = screen.availableGeometry()
        pos = widget.mapToGlobal(widget.rect().bottomLeft())
        if pos.y() + self.height() > geo.bottom():
            pos = widget.mapToGlobal(widget.rect().topLeft())
            pos.setY(pos.y() - self.height() - 4)
        else:
            pos.setY(pos.y() + 4)
        pos.setX(max(geo.left(), min(pos.x(), geo.right() - self.width())))
        self.move(pos)
        self.show()


class MiniSlider(QWidget):
    """Slim custom slider; the value is mapped non-linearly so thin sizes get precision."""

    valueChanged = Signal(float)

    def __init__(self, minimum: float = 1.0, maximum: float = 100.0, value: float = 4.0,
                 width: int = 90, parent=None):
        super().__init__(parent)
        self._min, self._max = minimum, maximum
        self._t = 0.0
        self._drag = False
        self._hover = False
        self.setFixedSize(width, 24)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.setMouseTracking(True)
        self.set_value(value, emit=False)

    def set_range(self, mn: float, mx: float) -> None:
        v = self.value()
        self._min, self._max = mn, mx
        self.set_value(v, emit=False)

    def value(self) -> float:
        return self._min + (self._max - self._min) * (self._t ** 2)

    def set_value(self, v: float, emit: bool = True) -> None:
        v = max(self._min, min(self._max, v))
        span = self._max - self._min
        t = ((v - self._min) / span) ** 0.5 if span > 0 else 0.0
        if abs(t - self._t) > 1e-9:
            self._t = t
            self.update()
            if emit:
                self.valueChanged.emit(self.value())

    def _set_from_x(self, x: float) -> None:
        pad = 9.0
        t = (x - pad) / max(1.0, self.width() - 2 * pad)
        t = max(0.0, min(1.0, t))
        self._t = t
        self.update()
        self.valueChanged.emit(self.value())

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._drag = True
            self._set_from_x(e.position().x())

    def mouseMoveEvent(self, e):
        self._hover = True
        if self._drag:
            self._set_from_x(e.position().x())
        self.update()

    def mouseReleaseEvent(self, e):
        self._drag = False

    def leaveEvent(self, e):
        self._hover = False
        self.update()

    def wheelEvent(self, e):
        step = 1 if e.angleDelta().y() > 0 else -1
        self.set_value(self.value() + step * max(1.0, (self._max - self._min) / 40))
        e.accept()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pad = 9.0
        y = self.height() / 2
        x0, x1 = pad, self.width() - pad
        p.setPen(QPen(QColor(theme.BORDER), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(x0, y), QPointF(x1, y))
        x = x0 + (x1 - x0) * self._t
        p.setPen(QPen(QColor(theme.ACCENT), 3, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap))
        p.drawLine(QPointF(x0, y), QPointF(x, y))
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor("#FFFFFF"))
        r = 6.5 if (self._hover or self._drag) else 5.5
        p.drawEllipse(QPointF(x, y), r, r)


class Toast(QWidget):
    """Small non-focusable notification that fades away."""

    def __init__(self):
        super().__init__(None, Qt.WindowType.FramelessWindowHint | Qt.WindowType.WindowStaysOnTopHint
                         | Qt.WindowType.Tool | Qt.WindowType.WindowDoesNotAcceptFocus
                         | Qt.WindowType.WindowTransparentForInput)
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        self.setAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)
        self._text = ""
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.timeout.connect(self._fade)
        self._anim = QPropertyAnimation(self, b"windowOpacity", self)
        self._anim.setDuration(260)
        self._anim.setEasingCurve(QEasingCurve.Type.InOutQuad)
        self._anim.finished.connect(self._after_anim)
        self._fading = False

    def show_message(self, text: str, anchor: QWidget | None = None, ms: int = 2400) -> None:
        self._text = text
        f = theme.ui_font(10)
        self.setFont(f)
        fm = self.fontMetrics()
        w = min(560, fm.horizontalAdvance(text) + 36)
        self.setFixedSize(w, 38)
        screen = None
        if anchor is not None and anchor.isVisible():
            screen = QApplication.screenAt(anchor.mapToGlobal(anchor.rect().center()))
        screen = screen or QApplication.primaryScreen()
        geo = screen.availableGeometry()
        self.move(geo.center().x() - w // 2, geo.bottom() - 90)
        self._anim.stop()
        self._fading = False
        self.setWindowOpacity(1.0)
        self.show()
        self.raise_()
        self.update()
        self._timer.start(ms)

    def _fade(self):
        self._fading = True
        self._anim.setStartValue(1.0)
        self._anim.setEndValue(0.0)
        self._anim.start()

    def _after_anim(self):
        if self._fading:
            self.hide()

    def paintEvent(self, e):
        p = QPainter(self)
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        r = QRectF(self.rect()).adjusted(1, 1, -1, -1)
        p.setPen(QPen(QColor(theme.BORDER), 1))
        bg = QColor(theme.BG_RAISED)
        bg.setAlpha(240)
        p.setBrush(bg)
        p.drawRoundedRect(r, 12, 12)
        p.setPen(QColor(theme.TEXT))
        p.drawText(r, Qt.AlignmentFlag.AlignCenter, self._text)
