"""Vector drawing items.

Every item lives in *document coordinates*, knows how to paint itself, hit-test,
transform (move / resize), and (de)serialize.  Items never reference widgets, so
the same code paints the screen, PNG exports and vector PDFs.
"""
from __future__ import annotations

import math
import uuid
from typing import Callable, Iterable

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (
    QBrush, QColor, QFont, QFontMetricsF, QPainter, QPainterPath,
    QPainterPathStroker, QPen, QPolygonF,
)

DEFAULT_FONT = "Segoe UI"
SHAPE_KINDS = ("line", "arrow", "rect", "ellipse", "triangle", "diamond")
CLOSED_SHAPES = ("rect", "ellipse", "triangle", "diamond")


def new_id() -> str:
    return uuid.uuid4().hex[:12]


# --------------------------------------------------------------------------- #
# geometry helpers
# --------------------------------------------------------------------------- #
def seg_distance(p: QPointF, a: QPointF, b: QPointF) -> float:
    """Distance from point *p* to segment *ab*."""
    ax, ay = a.x(), a.y()
    dx, dy = b.x() - ax, b.y() - ay
    l2 = dx * dx + dy * dy
    if l2 < 1e-12:
        return math.hypot(p.x() - ax, p.y() - ay)
    t = ((p.x() - ax) * dx + (p.y() - ay) * dy) / l2
    t = max(0.0, min(1.0, t))
    return math.hypot(p.x() - (ax + t * dx), p.y() - (ay + t * dy))


def simplify_points(pts: list[QPointF], eps: float) -> list[QPointF]:
    """Iterative Ramer-Douglas-Peucker simplification."""
    n = len(pts)
    if n < 3 or eps <= 0:
        return list(pts)
    keep = [False] * n
    keep[0] = keep[-1] = True
    stack = [(0, n - 1)]
    while stack:
        s, e = stack.pop()
        a, b = pts[s], pts[e]
        dmax, idx = 0.0, -1
        for i in range(s + 1, e):
            d = seg_distance(pts[i], a, b)
            if d > dmax:
                dmax, idx = d, i
        if idx >= 0 and dmax > eps:
            keep[idx] = True
            stack.append((s, idx))
            stack.append((idx, e))
    return [p for p, k in zip(pts, keep) if k]


def densify_points(pts: list[QPointF], max_gap: float) -> list[QPointF]:
    """Insert points so no two neighbours are further than *max_gap* apart."""
    if len(pts) < 2 or max_gap <= 0:
        return list(pts)
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        d = math.hypot(b.x() - a.x(), b.y() - a.y())
        if d > max_gap:
            steps = int(math.ceil(d / max_gap))
            for i in range(1, steps):
                t = i / steps
                out.append(QPointF(a.x() + (b.x() - a.x()) * t, a.y() + (b.y() - a.y()) * t))
        out.append(b)
    return out


def norm_fill(c) -> str | None:
    """Normalise a fill colour; keeps alpha as #AARRGGBB when translucent."""
    if not c:
        return None
    q = QColor(c)
    if not q.isValid():
        return None
    return q.name(QColor.NameFormat.HexArgb) if q.alpha() < 255 else q.name(QColor.NameFormat.HexRgb)


def _r(v: float) -> float:
    return round(float(v), 2)


def _pts_to_list(pts: Iterable[QPointF]) -> list[list[float]]:
    return [[_r(p.x()), _r(p.y())] for p in pts]


def _list_to_pts(data) -> list[QPointF]:
    return [QPointF(float(x), float(y)) for x, y in data]


def smooth_path(pts: list[QPointF]) -> QPainterPath:
    """Quadratic-midpoint smoothing through *pts*."""
    path = QPainterPath()
    n = len(pts)
    if n == 0:
        return path
    path.moveTo(pts[0])
    if n == 1:
        return path
    if n == 2:
        path.lineTo(pts[1])
        return path
    for i in range(1, n - 1):
        mid = QPointF((pts[i].x() + pts[i + 1].x()) / 2, (pts[i].y() + pts[i + 1].y()) / 2)
        path.quadTo(pts[i], mid)
    path.lineTo(pts[-1])
    return path


# --------------------------------------------------------------------------- #
# base item
# --------------------------------------------------------------------------- #
class Item:
    kind = "item"

    def __init__(self, color: str = "#E53935", width: float = 4.0, opacity: float = 1.0,
                 item_id: str | None = None):
        self.id = item_id or new_id()
        self.color = QColor(color).name(QColor.NameFormat.HexRgb)
        self.width = float(width)
        self.opacity = float(opacity)
        self._cache: dict = {}

    # -- geometry hooks -------------------------------------------------- #
    def _invalidate(self) -> None:
        self._cache = {}

    def geometry_points(self) -> list[QPointF]:
        raise NotImplementedError

    def map_points(self, fn: Callable[[QPointF], QPointF]) -> None:
        raise NotImplementedError

    def geometry_bounds(self) -> QRectF:
        pts = self.geometry_points()
        if not pts:
            return QRectF()
        xs = [p.x() for p in pts]
        ys = [p.y() for p in pts]
        return QRectF(min(xs), min(ys), max(xs) - min(xs), max(ys) - min(ys))

    def margin(self) -> float:
        return self.width / 2.0 + 1.0

    def bounds(self) -> QRectF:
        b = self._cache.get("bounds")
        if b is None:
            m = self.margin()
            b = self.geometry_bounds().adjusted(-m, -m, m, m)
            self._cache["bounds"] = b
        return b

    # -- behaviour ------------------------------------------------------- #
    def paint(self, p: QPainter) -> None:
        raise NotImplementedError

    def hit_test(self, pt: QPointF, tol: float = 3.0) -> bool:
        raise NotImplementedError

    def translate(self, dx: float, dy: float) -> None:
        self.map_points(lambda q: QPointF(q.x() + dx, q.y() + dy))

    def resize(self, old: QRectF, new: QRectF) -> None:
        """Map geometry from *old* rect into *new* rect."""
        sx = new.width() / old.width() if old.width() > 1e-9 else 1.0
        sy = new.height() / old.height() if old.height() > 1e-9 else 1.0
        ox, oy, nx, ny = old.left(), old.top(), new.left(), new.top()
        self.map_points(lambda q: QPointF(nx + (q.x() - ox) * sx, ny + (q.y() - oy) * sy))

    # -- (de)serialisation ---------------------------------------------- #
    def _style(self) -> dict:
        return {"color": self.color, "width": _r(self.width), "opacity": _r(self.opacity)}

    def to_dict(self) -> dict:
        d = {"kind": self.kind, "id": self.id}
        d.update(self._style())
        return d

    def state(self) -> dict:
        return self.to_dict()

    def apply_state(self, d: dict) -> None:
        self.color = QColor(d.get("color", self.color)).name(QColor.NameFormat.HexRgb)
        self.width = float(d.get("width", self.width))
        self.opacity = float(d.get("opacity", self.opacity))
        self._apply(d)
        self._invalidate()

    def _apply(self, d: dict) -> None:  # subclass hook
        pass

    def clone(self, new_id_: bool = True) -> "Item":
        c = item_from_dict(self.to_dict())
        if new_id_:
            c.id = new_id()
        return c

    def set_style(self, color: str | None = None, width: float | None = None,
                  opacity: float | None = None, fill: str | None | bool = False) -> None:
        if color is not None:
            self.color = QColor(color).name(QColor.NameFormat.HexRgb)
        if width is not None:
            self.width = float(width)
        if opacity is not None:
            self.opacity = float(opacity)
        self._invalidate()

    # -- painting helper ------------------------------------------------- #
    def _begin(self, p: QPainter) -> float:
        base = p.opacity()
        p.setOpacity(base * self.opacity)
        return base


# --------------------------------------------------------------------------- #
# freehand stroke (pen & highlighter)
# --------------------------------------------------------------------------- #
class Stroke(Item):
    kind = "stroke"

    def __init__(self, points: list[QPointF] | None = None, highlighter: bool = False, **kw):
        super().__init__(**kw)
        self.points: list[QPointF] = list(points or [])
        self.highlighter = bool(highlighter)

    def geometry_points(self):
        return self.points

    def map_points(self, fn):
        self.points = [fn(p) for p in self.points]
        self._invalidate()

    def add_point(self, p: QPointF) -> None:
        self.points.append(p)
        self._invalidate()

    def simplify(self, eps: float = 0.35) -> None:
        self.points = simplify_points(self.points, eps)
        self._invalidate()

    def path(self) -> QPainterPath:
        path = self._cache.get("path")
        if path is None:
            path = smooth_path(self.points)
            self._cache["path"] = path
        return path

    def paint(self, p: QPainter) -> None:
        if not self.points:
            return
        base = self._begin(p)
        col = QColor(self.color)
        if len(self.points) == 1:
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(col)
            c = self.points[0]
            if self.highlighter:
                p.drawRect(QRectF(c.x() - self.width / 4, c.y() - self.width / 2,
                                  self.width / 2, self.width))
            else:
                p.drawEllipse(c, self.width / 2, self.width / 2)
        else:
            cap = Qt.PenCapStyle.FlatCap if self.highlighter else Qt.PenCapStyle.RoundCap
            pen = QPen(col, self.width, Qt.PenStyle.SolidLine, cap, Qt.PenJoinStyle.RoundJoin)
            p.setPen(pen)
            p.setBrush(Qt.BrushStyle.NoBrush)
            p.drawPath(self.path())
        p.setOpacity(base)

    def hit_test(self, pt, tol=3.0):
        if not self.points:
            return False
        if not self.bounds().adjusted(-tol, -tol, tol, tol).contains(pt):
            return False
        r = self.width / 2.0 + tol
        if len(self.points) == 1:
            c = self.points[0]
            return math.hypot(pt.x() - c.x(), pt.y() - c.y()) <= r
        for a, b in zip(self.points, self.points[1:]):
            if seg_distance(pt, a, b) <= r:
                return True
        return False

    def to_dict(self):
        d = super().to_dict()
        d["highlighter"] = self.highlighter
        d["points"] = _pts_to_list(self.points)
        return d

    def _apply(self, d):
        if "points" in d:
            self.points = _list_to_pts(d["points"])
        self.highlighter = bool(d.get("highlighter", self.highlighter))

    def split_by_circle(self, center: QPointF, radius: float) -> list["Stroke"] | None:
        """Erase the part inside *radius* of *center*.

        Returns None if untouched, otherwise a list of replacement strokes
        (possibly empty when the whole stroke is erased).
        """
        r = radius + self.width / 2.0
        if not self.bounds().adjusted(-radius, -radius, radius, radius).contains(center):
            return None
        touched = False
        if len(self.points) == 1:
            c = self.points[0]
            return [] if math.hypot(center.x() - c.x(), center.y() - c.y()) <= r else None
        for a, b in zip(self.points, self.points[1:]):
            if seg_distance(center, a, b) <= r:
                touched = True
                break
        if not touched:
            return None
        pts = densify_points(self.points, max(1.5, radius / 2.0))
        runs: list[list[QPointF]] = []
        cur: list[QPointF] = []
        for q in pts:
            if math.hypot(q.x() - center.x(), q.y() - center.y()) <= r:
                if len(cur) > 1:
                    runs.append(cur)
                cur = []
            else:
                cur.append(q)
        if len(cur) > 1:
            runs.append(cur)
        out = []
        for run in runs:
            s = Stroke(run, self.highlighter, color=self.color, width=self.width,
                       opacity=self.opacity)
            out.append(s)
        return out


# --------------------------------------------------------------------------- #
# shapes: line, arrow, rectangle, ellipse, triangle, diamond
# --------------------------------------------------------------------------- #
class Shape(Item):
    kind = "shape"

    def __init__(self, shape: str = "rect", p1: QPointF | None = None, p2: QPointF | None = None,
                 fill: str | None = None, **kw):
        super().__init__(**kw)
        if shape not in SHAPE_KINDS:
            raise ValueError(f"unknown shape {shape!r}")
        self.shape = shape
        self.p1 = QPointF(p1) if p1 is not None else QPointF()
        self.p2 = QPointF(p2) if p2 is not None else QPointF()
        self.fill = norm_fill(fill)

    @property
    def closed(self) -> bool:
        return self.shape in CLOSED_SHAPES

    def rect(self) -> QRectF:
        return QRectF(self.p1, self.p2).normalized()

    def geometry_points(self):
        return [self.p1, self.p2]

    def map_points(self, fn):
        self.p1, self.p2 = fn(self.p1), fn(self.p2)
        self._invalidate()

    def head_size(self) -> float:
        return max(12.0, self.width * 3.6)

    def margin(self):
        m = self.width / 2.0 + 1.0
        if self.shape == "arrow":
            m += self.head_size() * 0.6
        return m

    # -- derived geometry (shared with SVG export) ------------------------ #
    def arrow_geometry(self):
        """Return (shaft_start, shaft_end, head_polygon) for an arrow."""
        a, b = self.p1, self.p2
        dx, dy = b.x() - a.x(), b.y() - a.y()
        length = math.hypot(dx, dy)
        if length < 1e-6:
            return a, b, []
        ux, uy = dx / length, dy / length
        h = min(self.head_size(), length * 0.9)
        hw = h * 0.42
        bx, by = b.x() - ux * h, b.y() - uy * h
        left = QPointF(bx - uy * hw, by + ux * hw)
        right = QPointF(bx + uy * hw, by - ux * hw)
        shaft_end = QPointF(b.x() - ux * h * 0.8, b.y() - uy * h * 0.8)
        return a, shaft_end, [QPointF(b), left, right]

    def polygon_points(self) -> list[QPointF]:
        r = self.rect()
        if self.shape == "triangle":
            return [QPointF(r.center().x(), r.top()), QPointF(r.right(), r.bottom()),
                    QPointF(r.left(), r.bottom())]
        if self.shape == "diamond":
            c = r.center()
            return [QPointF(c.x(), r.top()), QPointF(r.right(), c.y()),
                    QPointF(c.x(), r.bottom()), QPointF(r.left(), c.y())]
        return []

    def outline(self) -> QPainterPath:
        path = self._cache.get("outline")
        if path is not None:
            return path
        path = QPainterPath()
        if self.shape == "rect":
            path.addRect(self.rect())
        elif self.shape == "ellipse":
            path.addEllipse(self.rect())
        elif self.closed:
            pts = self.polygon_points()
            path.moveTo(pts[0])
            for q in pts[1:]:
                path.lineTo(q)
            path.closeSubpath()
        else:
            path.moveTo(self.p1)
            path.lineTo(self.p2)
        self._cache["outline"] = path
        return path

    # -- painting ---------------------------------------------------------- #
    def paint(self, p):
        base = self._begin(p)
        col = QColor(self.color)
        if self.shape == "line":
            p.setPen(QPen(col, self.width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                          Qt.PenJoinStyle.RoundJoin))
            p.drawLine(self.p1, self.p2)
        elif self.shape == "arrow":
            a, shaft_end, head = self.arrow_geometry()
            p.setPen(QPen(col, self.width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                          Qt.PenJoinStyle.RoundJoin))
            p.drawLine(a, shaft_end)
            if head:
                p.setPen(QPen(col, max(1.0, self.width * 0.35), Qt.PenStyle.SolidLine,
                              Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
                p.setBrush(col)
                p.drawPolygon(head)
        else:
            p.setPen(QPen(col, self.width, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                          Qt.PenJoinStyle.RoundJoin))
            p.setBrush(QBrush(QColor(self.fill)) if self.fill else Qt.BrushStyle.NoBrush)
            p.drawPath(self.outline())
        p.setOpacity(base)

    def hit_test(self, pt, tol=3.0):
        if not self.bounds().adjusted(-tol, -tol, tol, tol).contains(pt):
            return False
        r = self.width / 2.0 + tol
        if self.shape == "line":
            return seg_distance(pt, self.p1, self.p2) <= r
        if self.shape == "arrow":
            a, shaft_end, head = self.arrow_geometry()
            if seg_distance(pt, a, shaft_end) <= r:
                return True
            if head:
                hp = QPainterPath()
                hp.addPolygon(QPolygonF(head))
                return hp.contains(pt)
            return False
        path = self.outline()
        if self.fill and path.contains(pt):
            return True
        stroker = QPainterPathStroker()
        stroker.setWidth(self.width + 2 * tol)
        return stroker.createStroke(path).contains(pt)

    def set_style(self, color=None, width=None, opacity=None, fill=False):
        super().set_style(color, width, opacity)
        if fill is not False:
            self.fill = norm_fill(fill)

    def to_dict(self):
        d = super().to_dict()
        d.update({"shape": self.shape, "p1": [_r(self.p1.x()), _r(self.p1.y())],
                  "p2": [_r(self.p2.x()), _r(self.p2.y())], "fill": self.fill})
        return d

    def _apply(self, d):
        self.shape = d.get("shape", self.shape)
        if "p1" in d:
            self.p1 = QPointF(*d["p1"])
        if "p2" in d:
            self.p2 = QPointF(*d["p2"])
        self.fill = norm_fill(d.get("fill"))


# --------------------------------------------------------------------------- #
# text
# --------------------------------------------------------------------------- #
_REF = 100  # layout is measured at a 100px reference font, then scaled


class Text(Item):
    kind = "text"

    def __init__(self, pos: QPointF | None = None, text: str = "", size: float = 28.0,
                 bold: bool = False, italic: bool = False, family: str = DEFAULT_FONT, **kw):
        kw.setdefault("width", 0.0)
        super().__init__(**kw)
        self.pos = QPointF(pos) if pos is not None else QPointF()
        self.text = text
        self.size = float(size)
        self.bold = bool(bold)
        self.italic = bool(italic)
        self.family = family

    def _font(self) -> QFont:
        f = QFont(self.family)
        f.setPixelSize(_REF)
        f.setBold(self.bold)
        f.setItalic(self.italic)
        return f

    def _layout(self):
        lay = self._cache.get("layout")
        if lay is None:
            fm = QFontMetricsF(self._font())
            lines = self.text.split("\n")
            w = max((fm.horizontalAdvance(l) for l in lines), default=0.0)
            lay = (max(w, fm.horizontalAdvance(" ")), fm.lineSpacing() * len(lines),
                   fm.ascent(), fm.lineSpacing(), lines)
            self._cache["layout"] = lay
        return lay

    @property
    def scale(self) -> float:
        return self.size / _REF

    def line_metrics(self):
        """(ascent, line_height) in document units."""
        _, _, asc, lh, _ = self._layout()
        return asc * self.scale, lh * self.scale

    def geometry_points(self):
        w, h, *_ = self._layout()
        s = self.scale
        return [self.pos, QPointF(self.pos.x() + w * s, self.pos.y() + h * s)]

    def map_points(self, fn):
        self.pos = fn(self.pos)
        self._invalidate()

    def margin(self):
        return 2.0

    def resize(self, old: QRectF, new: QRectF) -> None:
        sy = new.height() / old.height() if old.height() > 1e-9 else 1.0
        sx = new.width() / old.width() if old.width() > 1e-9 else 1.0
        s = sy if abs(sy - 1) >= abs(sx - 1) else sx
        self.size = max(4.0, self.size * s)
        self.pos = QPointF(new.left() + (self.pos.x() - old.left()) * s,
                           new.top() + (self.pos.y() - old.top()) * s)
        self._invalidate()

    def paint(self, p):
        if not self.text:
            return
        base = self._begin(p)
        _, _, asc, lh, lines = self._layout()
        p.save()
        p.translate(self.pos)
        p.scale(self.scale, self.scale)
        p.setFont(self._font())
        p.setPen(QColor(self.color))
        for i, line in enumerate(lines):
            p.drawText(QPointF(0, i * lh + asc), line)
        p.restore()
        p.setOpacity(base)

    def hit_test(self, pt, tol=3.0):
        return self.bounds().adjusted(-tol, -tol, tol, tol).contains(pt)

    def set_style(self, color=None, width=None, opacity=None, fill=False):
        super().set_style(color, None, opacity)

    def to_dict(self):
        d = super().to_dict()
        d.update({"pos": [_r(self.pos.x()), _r(self.pos.y())], "text": self.text,
                  "size": _r(self.size), "bold": self.bold, "italic": self.italic,
                  "family": self.family})
        return d

    def _apply(self, d):
        if "pos" in d:
            self.pos = QPointF(*d["pos"])
        self.text = d.get("text", self.text)
        self.size = float(d.get("size", self.size))
        self.bold = bool(d.get("bold", self.bold))
        self.italic = bool(d.get("italic", self.italic))
        self.family = d.get("family", self.family)


# --------------------------------------------------------------------------- #
# factory
# --------------------------------------------------------------------------- #
def item_from_dict(d: dict) -> Item:
    kind = d.get("kind")
    common = dict(color=d.get("color", "#000000"), width=d.get("width", 4.0),
                  opacity=d.get("opacity", 1.0), item_id=d.get("id"))
    if kind == "stroke":
        return Stroke(_list_to_pts(d.get("points", [])), d.get("highlighter", False), **common)
    if kind == "shape":
        return Shape(d.get("shape", "rect"), QPointF(*d.get("p1", (0, 0))),
                     QPointF(*d.get("p2", (0, 0))), d.get("fill"), **common)
    if kind == "text":
        common.pop("width")
        return Text(QPointF(*d.get("pos", (0, 0))), d.get("text", ""), d.get("size", 28.0),
                    d.get("bold", False), d.get("italic", False),
                    d.get("family", DEFAULT_FONT), **common)
    raise ValueError(f"unknown item kind {kind!r}")
