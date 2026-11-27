"""Interactive drawing tools.  A tool turns mouse/keyboard events into document edits."""
from __future__ import annotations

import math
import time
from collections import deque
from dataclasses import dataclass

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QCursor, QPainter, QPen, QPixmap, QRadialGradient

from ..core.items import Shape, Stroke, Text
from . import theme

LEFT = Qt.MouseButton.LeftButton
RIGHT = Qt.MouseButton.RightButton
SHIFT = Qt.KeyboardModifier.ShiftModifier
CTRL = Qt.KeyboardModifier.ControlModifier
ALT = Qt.KeyboardModifier.AltModifier


@dataclass
class ToolEvent:
    pos: QPointF          # document coordinates
    screen: QPointF       # widget coordinates
    button: Qt.MouseButton
    modifiers: Qt.KeyboardModifier


def brush_cursor(diameter: float, color: str | None = None, dpr: float = 1.0) -> QCursor:
    """Circular brush-size cursor visible on any background."""
    d = int(max(8, min(diameter, 200)))
    size = d + 6
    pm = QPixmap(int(size * dpr), int(size * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    c = QPointF(size / 2, size / 2)
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.setPen(QPen(QColor(0, 0, 0, 170), 2.2))
    p.drawEllipse(c, d / 2, d / 2)
    p.setPen(QPen(QColor(255, 255, 255, 235), 1.2))
    p.drawEllipse(c, d / 2, d / 2)
    if color:
        p.setPen(Qt.PenStyle.NoPen)
        p.setBrush(QColor(color))
        p.drawEllipse(c, min(2.2, d / 4), min(2.2, d / 4))
    p.end()
    return QCursor(pm, size // 2, size // 2)


class Tool:
    name = ""

    def __init__(self, surface):
        self.s = surface

    def activate(self) -> None: ...
    def deactivate(self) -> None:
        self.cancel()

    def cancel(self) -> None: ...
    def press(self, ev: ToolEvent) -> None: ...
    def move(self, ev: ToolEvent) -> None: ...
    def release(self, ev: ToolEvent) -> None: ...
    def double_click(self, ev: ToolEvent) -> None: ...
    def key_press(self, e) -> bool:
        return False

    def cursor(self) -> QCursor:
        return QCursor(Qt.CursorShape.CrossCursor)

    def paint_doc(self, p: QPainter) -> None: ...
    def paint_screen(self, p: QPainter) -> None: ...


# --------------------------------------------------------------------------- #
class PenTool(Tool):
    """Freehand ink.  Hold Shift for a straight line."""

    def __init__(self, surface, highlighter: bool = False):
        super().__init__(surface)
        self.hl = highlighter
        self.name = "highlighter" if highlighter else "pen"
        self.stroke: Stroke | None = None
        self._start = QPointF()
        self._last = QPointF()

    def cancel(self):
        if self.stroke is not None:
            self.s.update_doc_rect(self.stroke.bounds())
        self.stroke = None
        self.s.preview = None

    def press(self, ev):
        if ev.button != LEFT or not self.s.can_draw():
            return
        t = self.s.tools
        self.stroke = Stroke([ev.pos], self.hl, color=t.color_for(self.name),
                             width=t.width_for(self.name), opacity=t.opacity_for(self.name))
        self.s.preview = self.stroke
        self._start = QPointF(ev.pos)
        self._raw = [QPointF(ev.pos)]
        self._last = QPointF(ev.screen)
        self._shift_mode = False
        self.s.update_doc_rect(self.stroke.bounds())

    def move(self, ev):
        st = self.stroke
        if st is None:
            return
        old = QRectF(st.bounds())
        shift = bool(ev.modifiers & SHIFT)
        if shift:
            st.points = [self._start, QPointF(ev.pos)]
        else:
            d = math.hypot(ev.screen.x() - self._last.x(), ev.screen.y() - self._last.y())
            if d >= 1.2:
                self._raw.append(QPointF(ev.pos))
                self._last = QPointF(ev.screen)
            elif not self._shift_mode:
                return
            st.points = self._raw
        st._invalidate()
        full = shift or self._shift_mode
        self._shift_mode = shift
        self.s.update_doc_rect(old.united(st.bounds()) if full else self._tail_rect(st))

    _shift_mode = False

    def _tail_rect(self, st: Stroke) -> QRectF:
        pts = st.points[-4:]
        xs = [q.x() for q in pts]
        ys = [q.y() for q in pts]
        m = st.width / 2 + 2
        return QRectF(min(xs) - m, min(ys) - m, max(xs) - min(xs) + 2 * m, max(ys) - min(ys) + 2 * m)

    def release(self, ev):
        st = self.stroke
        if st is None:
            return
        self.stroke = None
        self.s.preview = None
        self._shift_mode = False
        st.simplify(0.3 / max(self.s.view.zoom, 0.01))
        self.s.doc.add_item(st, text="Highlight" if self.hl else "Pen")
        self.s.update_doc_rect(st.bounds())

    def cursor(self):
        t = self.s.tools
        return brush_cursor(t.width_for(self.name) * self.s.view.zoom, t.color_for(self.name),
                            self.s.devicePixelRatioF())


# --------------------------------------------------------------------------- #
class EraserTool(Tool):
    """Partial-stroke eraser; hold Ctrl to remove whole objects instead."""

    name = "eraser"

    def __init__(self, surface):
        super().__init__(surface)
        self._layer = None
        self._before: list = []
        self._last = QPointF()
        self._changed = False

    @property
    def radius(self) -> float:
        return self.s.tools.width_for("eraser") / 2.0

    def cancel(self):
        if self._layer is not None:
            self._layer.items = list(self._before)
            self.s.invalidate()
        self._layer = None
        self._changed = False

    def press(self, ev):
        if ev.button not in (LEFT, RIGHT) or not self.s.can_draw():
            return
        self._layer = self.s.doc.active_layer
        self._before = list(self._layer.items)
        self._changed = False
        self._last = QPointF(ev.pos)
        self._apply(ev.pos, bool(ev.modifiers & CTRL))

    def move(self, ev):
        if self._layer is None:
            return
        whole = bool(ev.modifiers & CTRL)
        a, b = self._last, ev.pos
        dist = math.hypot(b.x() - a.x(), b.y() - a.y())
        step = max(1.0, self.radius / 2.0)
        n = max(1, int(dist / step))
        for i in range(1, n + 1):
            t = i / n
            self._apply(QPointF(a.x() + (b.x() - a.x()) * t, a.y() + (b.y() - a.y()) * t), whole)
        self._last = QPointF(b)

    def _apply(self, pt: QPointF, whole: bool) -> None:
        layer = self._layer
        r = self.radius
        out = []
        changed = False
        whole = whole or self.s.tools.eraser_whole_objects
        for it in layer.items:
            if isinstance(it, Stroke) and not whole:
                parts = it.split_by_circle(pt, r)
                if parts is None:
                    out.append(it)
                else:
                    out.extend(parts)
                    changed = True
            elif it.hit_test(pt, r):
                changed = True
            else:
                out.append(it)
        if changed:
            layer.items = out
            self._changed = True
            self.s.invalidate()
            self.s.update_doc_rect(QRectF(pt.x() - r - 4, pt.y() - r - 4, 2 * r + 8, 2 * r + 8))

    def release(self, ev):
        layer, self._layer = self._layer, None
        if layer is not None and self._changed:
            self.s.doc.set_layer_items(layer, list(layer.items), "Erase", applied=True,
                                       before=self._before)
            self.s.invalidate()
        self._changed = False
        self._before = []

    def cursor(self):
        return brush_cursor(self.radius * 2 * self.s.view.zoom, None, self.s.devicePixelRatioF())


# --------------------------------------------------------------------------- #
class ShapeTool(Tool):
    """Line / arrow / rectangle / ellipse / triangle / diamond.

    Shift = constrain (square, circle, 15-degree lines); Alt = draw from centre.
    """

    def __init__(self, surface, shape: str):
        super().__init__(surface)
        self.shape = shape
        self.name = shape
        self.item: Shape | None = None
        self._start = QPointF()

    def cancel(self):
        if self.item is not None:
            self.s.update_doc_rect(self.item.bounds())
        self.item = None
        self.s.preview = None

    def press(self, ev):
        if ev.button != LEFT or not self.s.can_draw():
            return
        t = self.s.tools
        fill = t.fill_color(t.color_for(self.shape)) if self.shape in ("rect", "ellipse", "triangle", "diamond") else None
        self.item = Shape(self.shape, ev.pos, ev.pos, fill, color=t.color_for(self.shape),
                          width=t.width_for(self.shape), opacity=t.opacity_for(self.shape))
        self._start = QPointF(ev.pos)
        self.s.preview = self.item

    def _constrain(self, pos: QPointF, mods) -> tuple[QPointF, QPointF]:
        a = QPointF(self._start)
        b = QPointF(pos)
        if mods & SHIFT:
            dx, dy = b.x() - a.x(), b.y() - a.y()
            if self.shape in ("line", "arrow"):
                ang = math.atan2(dy, dx)
                snap = round(ang / (math.pi / 12)) * (math.pi / 12)
                length = math.hypot(dx, dy)
                b = QPointF(a.x() + length * math.cos(snap), a.y() + length * math.sin(snap))
            else:
                m = max(abs(dx), abs(dy))
                b = QPointF(a.x() + math.copysign(m, dx or 1), a.y() + math.copysign(m, dy or 1))
        if (mods & ALT) and self.shape not in ("line", "arrow"):
            a = QPointF(2 * self._start.x() - b.x(), 2 * self._start.y() - b.y())
        return a, b

    def move(self, ev):
        it = self.item
        if it is None:
            return
        old = QRectF(it.bounds())
        it.p1, it.p2 = self._constrain(ev.pos, ev.modifiers)
        it._invalidate()
        self.s.update_doc_rect(old.united(it.bounds()))

    def release(self, ev):
        it = self.item
        if it is None:
            return
        self.move(ev)
        self.item = None
        self.s.preview = None
        z = self.s.view.zoom
        if math.hypot(it.p2.x() - it.p1.x(), it.p2.y() - it.p1.y()) * z < 4:
            self.s.update_doc_rect(it.bounds())
            return
        self.s.doc.add_item(it, text=self.shape.capitalize())
        self.s.update_doc_rect(it.bounds())

    def cursor(self):
        return QCursor(Qt.CursorShape.CrossCursor)


# --------------------------------------------------------------------------- #
class TextTool(Tool):
    name = "text"

    def press(self, ev):
        if ev.button != LEFT:
            return
        hit = self.s.doc.hit_test(ev.pos, 3 / self.s.view.zoom)
        if isinstance(hit, Text) and self.s.doc.is_editable(hit):
            self.s.begin_text_edit(item=hit)
        elif self.s.can_draw():
            self.s.begin_text_edit(pos=ev.pos)

    def cursor(self):
        return QCursor(Qt.CursorShape.IBeamCursor)


# --------------------------------------------------------------------------- #
HANDLES = ("tl", "t", "tr", "r", "br", "b", "bl", "l")
_HANDLE_CURSOR = {
    "tl": Qt.CursorShape.SizeFDiagCursor, "br": Qt.CursorShape.SizeFDiagCursor,
    "tr": Qt.CursorShape.SizeBDiagCursor, "bl": Qt.CursorShape.SizeBDiagCursor,
    "t": Qt.CursorShape.SizeVerCursor, "b": Qt.CursorShape.SizeVerCursor,
    "l": Qt.CursorShape.SizeHorCursor, "r": Qt.CursorShape.SizeHorCursor,
}


def handle_points(r: QRectF) -> dict[str, QPointF]:
    c = r.center()
    return {"tl": r.topLeft(), "t": QPointF(c.x(), r.top()), "tr": r.topRight(),
            "r": QPointF(r.right(), c.y()), "br": r.bottomRight(),
            "b": QPointF(c.x(), r.bottom()), "bl": r.bottomLeft(), "l": QPointF(r.left(), c.y())}


def resized_rect(orig: QRectF, handle: str, pos: QPointF, keep_aspect: bool, min_size: float = 4.0) -> QRectF:
    l, t, r, b = orig.left(), orig.top(), orig.right(), orig.bottom()
    if keep_aspect and len(handle) == 2:
        ax = r if "l" in handle else l
        ay = b if "t" in handle else t
        sx = -1 if "l" in handle else 1
        sy = -1 if "t" in handle else 1
        w = max(min_size, (pos.x() - ax) * sx)
        h = max(min_size, (pos.y() - ay) * sy)
        s = max(w / max(orig.width(), 1e-6), h / max(orig.height(), 1e-6))
        w, h = orig.width() * s, orig.height() * s
        nx = ax if sx > 0 else ax - w
        ny = ay if sy > 0 else ay - h
        return QRectF(nx, ny, max(w, min_size), max(h, min_size))
    if "l" in handle:
        l = min(pos.x(), r - min_size)
    if "r" in handle:
        r = max(pos.x(), l + min_size)
    if "t" in handle:
        t = min(pos.y(), b - min_size)
    if "b" in handle:
        b = max(pos.y(), t + min_size)
    return QRectF(QPointF(l, t), QPointF(r, b))


class SelectTool(Tool):
    """Click / marquee select, drag to move, handles to resize."""

    name = "select"
    HANDLE_PX = 7.0

    def __init__(self, surface):
        super().__init__(surface)
        self._mode = None          # 'move' | 'resize' | 'marquee'
        self._press = QPointF()
        self._last = QPointF()
        self._before: list[dict] = []
        self._orig_rect = QRectF()
        self._handle = ""
        self._marquee = QRectF()
        self._moved = False
        self._toggle_on_release = None
        self._additive = False

    # -- helpers --------------------------------------------------------- #
    def _sel_rect_screen(self) -> QRectF | None:
        r = self.s.selection_bounds()
        if r is None:
            return None
        return self.s.view.transform().mapRect(r)

    def handle_at(self, screen: QPointF) -> str:
        r = self._sel_rect_screen()
        if r is None:
            return ""
        for name, pt in handle_points(r).items():
            if abs(pt.x() - screen.x()) <= self.HANDLE_PX and abs(pt.y() - screen.y()) <= self.HANDLE_PX:
                return name
        return ""

    def cancel(self):
        if self._mode in ("move", "resize") and self._before:
            for it, st in zip(self.s.selection, self._before):
                it.apply_state(st)
        self._mode = None
        self.s.clear_live()
        self.s.invalidate()
        self.s.update()

    # -- events ---------------------------------------------------------- #
    def press(self, ev):
        if ev.button != LEFT:
            return
        s = self.s
        self._moved = False
        self._toggle_on_release = None
        self._additive = bool(ev.modifiers & (SHIFT | CTRL))
        h = self.handle_at(ev.screen)
        if h and all(s.doc.is_editable(i) for i in s.selection):
            self._begin_transform("resize", ev)
            self._handle = h
            self._orig_rect = QRectF(s.selection_bounds())
            return
        hit = s.doc.hit_test(ev.pos, 4 / s.view.zoom)
        if hit is not None:
            if hit in s.selection:
                if self._additive:
                    self._toggle_on_release = hit
            elif self._additive:
                s.set_selection(s.selection + [hit])
            else:
                s.set_selection([hit])
            self._begin_transform("move", ev)
            return
        if not self._additive:
            s.set_selection([])
        self._mode = "marquee"
        self._press = QPointF(ev.pos)
        self._marquee = QRectF(ev.pos, ev.pos)

    def _begin_transform(self, mode, ev):
        s = self.s
        self._mode = mode
        self._press = QPointF(ev.pos)
        self._last = QPointF(ev.pos)
        self._before = [i.state() for i in s.selection]

    def move(self, ev):
        s = self.s
        if self._mode is None:
            h = self.handle_at(ev.screen)
            if h:
                s.setCursor(QCursor(_HANDLE_CURSOR[h]))
            elif s.doc.hit_test(ev.pos, 4 / s.view.zoom) is not None:
                s.setCursor(QCursor(Qt.CursorShape.SizeAllCursor))
            else:
                s.setCursor(QCursor(Qt.CursorShape.ArrowCursor))
            return
        if self._mode == "marquee":
            self._marquee = QRectF(self._press, ev.pos).normalized()
            s.update()
            return
        if not self._moved:
            if math.hypot(ev.screen.x() - s.view.to_screen(self._press).x(),
                          ev.screen.y() - s.view.to_screen(self._press).y()) < 3:
                return
            self._moved = True
            if not all(s.doc.is_editable(i) for i in s.selection):
                self._mode = None
                s.message.emit("Layer is locked")
                return
            s.set_live(s.selection)
        if self._mode == "move":
            dx, dy = ev.pos.x() - self._last.x(), ev.pos.y() - self._last.y()
            for it in s.selection:
                it.translate(dx, dy)
            self._last = QPointF(ev.pos)
        elif self._mode == "resize":
            from ..core.items import Text
            keep = bool(ev.modifiers & SHIFT) or all(isinstance(i, Text) for i in s.selection)
            new = resized_rect(self._orig_rect, self._handle, ev.pos, keep)
            old_geo, new_geo = self._geometry_rects(new)
            for it, st in zip(s.selection, self._before):
                it.apply_state(st)
                it.resize(old_geo, new_geo)
        s.update()

    def release(self, ev):
        s = self.s
        mode, self._mode = self._mode, None
        if mode == "marquee":
            items = s.doc.items_in_rect(self._marquee)
            if self._additive:
                items = s.selection + [i for i in items if i not in s.selection]
            s.set_selection(items)
            self._marquee = QRectF()
            s.update()
            return
        if mode in ("move", "resize"):
            s.clear_live()
            if self._moved:
                s.doc.commit_change(list(s.selection), self._before,
                                    "Move" if mode == "move" else "Resize")
            elif self._toggle_on_release is not None:
                s.set_selection([i for i in s.selection if i is not self._toggle_on_release])
            s.invalidate()
            s.update()
            s.selection_changed.emit()

    def _geometry_rects(self, new: QRectF) -> tuple[QRectF, QRectF]:
        """Map the padded (visual) selection rects onto raw geometry rects.

        Items are resized by geometry; insetting by the stroke padding makes the
        *visible* edge follow the cursor exactly.
        """
        sel = self.s.selection
        geo = QRectF(sel[0].geometry_bounds())
        for it in sel[1:]:
            geo = geo.united(it.geometry_bounds())
        o = self._orig_rect
        pl, pt = geo.left() - o.left(), geo.top() - o.top()
        pr, pb = o.right() - geo.right(), o.bottom() - geo.bottom()
        nw = max(1.0, new.width() - pl - pr)
        nh = max(1.0, new.height() - pt - pb)
        return geo, QRectF(new.left() + pl, new.top() + pt, nw, nh)

    def double_click(self, ev):
        hit = self.s.doc.hit_test(ev.pos, 4 / self.s.view.zoom)
        if isinstance(hit, Text) and self.s.doc.is_editable(hit):
            self.s.set_selection([])
            self.s.begin_text_edit(item=hit)

    def paint_screen(self, p: QPainter):
        s = self.s
        r = self._sel_rect_screen()
        if r is not None and s.selection:
            p.save()
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            accent = QColor(theme.ACCENT)
            if len(s.selection) > 1:
                p.setPen(QPen(QColor(accent.red(), accent.green(), accent.blue(), 120), 1, Qt.PenStyle.DashLine))
                for it in s.selection:
                    p.drawRect(s.view.transform().mapRect(it.bounds()))
            p.setPen(QPen(accent, 1.5))
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawRect(r)
            p.setBrush(QColor("#FFFFFF"))
            for pt in handle_points(r).values():
                p.drawRoundedRect(QRectF(pt.x() - 4.5, pt.y() - 4.5, 9, 9), 2.5, 2.5)
            p.restore()
        if self._mode == "marquee" and not self._marquee.isNull():
            p.save()
            a = QColor(theme.ACCENT)
            fill = QColor(a)
            fill.setAlpha(36)
            p.setPen(QPen(a, 1))
            p.setBrush(fill)
            p.drawRect(s.view.transform().mapRect(self._marquee))
            p.restore()

    def cursor(self):
        return QCursor(Qt.CursorShape.ArrowCursor)


# --------------------------------------------------------------------------- #
class HandTool(Tool):
    name = "hand"

    def cursor(self):
        return QCursor(Qt.CursorShape.OpenHandCursor)


# --------------------------------------------------------------------------- #
class LaserTrail:
    """Fading trail of recent pointer positions (screen coordinates)."""

    LIFETIME = 0.75

    def __init__(self):
        self.points: deque[tuple[QPointF, float]] = deque(maxlen=256)

    def add(self, pt: QPointF) -> None:
        now = time.monotonic()
        if self.points and (self.points[-1][0] - pt).manhattanLength() < 1.0:
            return
        self.points.append((QPointF(pt), now))

    def prune(self) -> None:
        cutoff = time.monotonic() - self.LIFETIME
        while self.points and self.points[0][1] < cutoff:
            self.points.popleft()

    def clear(self) -> None:
        self.points.clear()

    def __bool__(self):
        return bool(self.points)

    def bounds(self, pad: float) -> QRectF | None:
        if not self.points:
            return None
        xs = [p.x() for p, _ in self.points]
        ys = [p.y() for p, _ in self.points]
        return QRectF(min(xs) - pad, min(ys) - pad, max(xs) - min(xs) + 2 * pad,
                      max(ys) - min(ys) + 2 * pad)

    def paint(self, p: QPainter, color: QColor, radius: float, pos: QPointF | None) -> None:
        now = time.monotonic()
        p.save()
        p.setRenderHint(QPainter.RenderHint.Antialiasing)
        pts = list(self.points)
        for (a, ta), (b, tb) in zip(pts, pts[1:]):
            age = (now - tb) / self.LIFETIME
            alpha = max(0.0, 1.0 - age)
            c = QColor(color)
            c.setAlphaF(0.55 * alpha)
            p.setPen(QPen(c, max(1.0, radius * 1.2 * alpha), Qt.PenStyle.SolidLine,
                          Qt.PenCapStyle.RoundCap))
            p.drawLine(a, b)
        if pos is not None:
            g = QRadialGradient(pos, radius * 2.4)
            glow = QColor(color)
            glow.setAlpha(110)
            g.setColorAt(0.0, glow)
            glow.setAlpha(0)
            g.setColorAt(1.0, glow)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(g)
            p.drawEllipse(pos, radius * 2.4, radius * 2.4)
            p.setBrush(color)
            p.drawEllipse(pos, radius * 0.75, radius * 0.75)
            p.setBrush(QColor(255, 255, 255, 235))
            p.drawEllipse(pos, radius * 0.32, radius * 0.32)
        p.restore()


class LaserTool(Tool):
    """Pointer highlight with a fading trail.  Nothing is added to the document."""

    name = "laser"

    def move(self, ev):
        self.s.laser_move(ev.screen)

    def press(self, ev):
        self.s.laser_move(ev.screen)

    def cursor(self):
        return QCursor(Qt.CursorShape.BlankCursor)


def make_tools(surface) -> dict[str, Tool]:
    tools: dict[str, Tool] = {
        "select": SelectTool(surface),
        "pen": PenTool(surface),
        "highlighter": PenTool(surface, True),
        "eraser": EraserTool(surface),
        "text": TextTool(surface),
        "hand": HandTool(surface),
        "laser": LaserTool(surface),
    }
    for shape in ("line", "arrow", "rect", "ellipse", "triangle", "diamond"):
        tools[shape] = ShapeTool(surface, shape)
    return tools
