"""Code-drawn vector icons (24x24 grid) - crisp at any DPI, no image assets."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPainterPath, QPen, QPixmap, QPolygonF

_ICONS: dict = {}


def icon(name):
    def deco(fn):
        _ICONS[name] = fn
        return fn
    return deco


def _L(p, x1, y1, x2, y2):
    p.drawLine(QPointF(x1, y1), QPointF(x2, y2))


def _poly(p, pts, fill=False, close=True):
    poly = QPolygonF([QPointF(x, y) for x, y in pts])
    if fill:
        p.save()
        c = p.pen().color()
        c.setAlphaF(0.28)
        p.setBrush(c)
        p.drawPolygon(poly)
        p.restore()
    elif close:
        p.drawPolygon(poly)
    else:
        p.drawPolyline(poly)


_COLOR = {"c": QColor("white")}


def _cur(p):
    return _COLOR["c"]


# ----------------------------------------------------------------- tools -- #
@icon("select")
def _select(p):
    _poly(p, [(6, 3), (18.5, 13), (12.5, 14), (15.5, 20.5), (12.8, 21.7), (9.8, 15.3), (6, 18.5)])


@icon("pen")
def _pen(p):
    _poly(p, [(4, 20), (5.2, 15), (16, 4.2), (19.8, 8), (9, 18.8)])
    _L(p, 13.5, 6.8, 17.2, 10.5)


@icon("highlighter")
def _hl(p):
    _poly(p, [(14.5, 3.5), (20.5, 9.5), (11.5, 18.5), (5.5, 12.5)])
    _poly(p, [(5.5, 12.5), (11.5, 18.5), (8.5, 19.5), (4.5, 19.5), (4.5, 16)], close=True)
    _L(p, 13, 21, 21, 21)


@icon("eraser")
def _eraser(p):
    _poly(p, [(3.5, 15), (13.5, 5), (20, 11.5), (11, 20.5), (7, 20.5)])
    _L(p, 8.2, 10.3, 14.7, 16.8)
    _L(p, 11, 20.5, 21, 20.5)


@icon("line")
def _line(p):
    _L(p, 5.5, 18.5, 18.5, 5.5)
    p.save(); p.setBrush(_cur(p)); p.drawEllipse(QPointF(5, 19), 1.8, 1.8); p.drawEllipse(QPointF(19, 5), 1.8, 1.8); p.restore()


@icon("arrow")
def _arrow(p):
    _L(p, 4.5, 19.5, 19, 5)
    _L(p, 10.5, 5, 19, 5)
    _L(p, 19, 5, 19, 13.5)


@icon("rect")
def _rect(p):
    p.drawRoundedRect(QRectF(4, 6, 16, 12), 2.2, 2.2)


@icon("rect_fill")
def _rect_fill(p):
    p.save()
    c = QColor(_cur(p)); c.setAlphaF(0.35)
    p.setBrush(c)
    p.drawRoundedRect(QRectF(4, 6, 16, 12), 2.2, 2.2)
    p.restore()


@icon("rect_solid")
def _rect_solid(p):
    p.save()
    p.setBrush(_cur(p))
    p.drawRoundedRect(QRectF(4, 6, 16, 12), 2.2, 2.2)
    p.restore()


@icon("ellipse")
def _ellipse(p):
    p.drawEllipse(QPointF(12, 12), 8.3, 6.5)


@icon("triangle")
def _triangle(p):
    _poly(p, [(12, 4.5), (20.5, 19), (3.5, 19)])


@icon("diamond")
def _diamond(p):
    _poly(p, [(12, 3), (21, 12), (12, 21), (3, 12)])


@icon("text")
def _text(p):
    _L(p, 5.5, 6, 18.5, 6)
    _L(p, 12, 6, 12, 19)
    _L(p, 9, 19, 15, 19)


@icon("laser")
def _laser(p):
    import math
    p.save(); p.setBrush(_cur(p)); p.drawEllipse(QPointF(12, 12), 3, 3); p.restore()
    for i in range(8):
        a = i * math.pi / 4
        _L(p, 12 + 6.2 * math.cos(a), 12 + 6.2 * math.sin(a), 12 + 9 * math.cos(a), 12 + 9 * math.sin(a))


@icon("hand")
def _hand(p):
    _L(p, 12, 3.5, 12, 20.5)
    _L(p, 3.5, 12, 20.5, 12)
    _poly(p, [(9, 6.5), (12, 3.5), (15, 6.5)], close=False)
    _poly(p, [(9, 17.5), (12, 20.5), (15, 17.5)], close=False)
    _poly(p, [(6.5, 9), (3.5, 12), (6.5, 15)], close=False)
    _poly(p, [(17.5, 9), (20.5, 12), (17.5, 15)], close=False)


@icon("interact")
def _interact(p):
    _poly(p, [(5, 3.5), (5, 17.5), (8.8, 14), (11.5, 20), (14, 19), (11.3, 13), (16.5, 13)])
    p.save()
    p.drawArc(QRectF(13, 3.5, 7, 7), 100 * 16, -170 * 16)
    p.restore()


@icon("draw")
def _draw(p):
    _pen(p)


@icon("canvas")
def _canvas(p):
    p.drawRoundedRect(QRectF(3.5, 4.5, 17, 15), 2.5, 2.5)
    path = QPainterPath(QPointF(7, 15.5))
    path.lineTo(10, 11.5); path.lineTo(13, 14.5); path.lineTo(17, 9)
    p.drawPath(path)


@icon("board")
def _board(p):
    p.drawRoundedRect(QRectF(3.5, 4.5, 17, 11), 1.8, 1.8)
    _L(p, 12, 15.5, 12, 20)
    _L(p, 8, 20, 16, 20)


# --------------------------------------------------------------- actions -- #
@icon("undo")
def _undo(p):
    path = QPainterPath(QPointF(5.5, 9.5))
    path.lineTo(14, 9.5)
    path.cubicTo(18.5, 9.5, 20.5, 12.5, 20.5, 15)
    path.cubicTo(20.5, 18, 18, 20, 14.5, 20)
    path.lineTo(9, 20)
    p.drawPath(path)
    _poly(p, [(9.5, 5), (5.5, 9.5), (9.5, 14)], close=False)


@icon("redo")
def _redo(p):
    p.save()
    p.translate(24, 0)
    p.scale(-1, 1)
    _undo(p)
    p.restore()


@icon("trash")
def _trash(p):
    _L(p, 4.5, 7, 19.5, 7)
    _poly(p, [(9, 7), (9, 4.5), (15, 4.5), (15, 7)], close=False)
    _poly(p, [(6.5, 7), (7.5, 20), (16.5, 20), (17.5, 7)])
    _L(p, 10.3, 10.5, 10.5, 16.5)
    _L(p, 13.7, 10.5, 13.5, 16.5)


@icon("camera")
def _camera(p):
    p.drawRoundedRect(QRectF(3, 7, 18, 13), 3, 3)
    _poly(p, [(8, 7), (9.6, 4.5), (14.4, 4.5), (16, 7)], close=False)
    p.drawEllipse(QPointF(12, 13.5), 3.6, 3.6)


@icon("region")
def _region(p):
    for pts in ([(4, 9), (4, 4), (9, 4)], [(15, 4), (20, 4), (20, 9)],
                [(20, 15), (20, 20), (15, 20)], [(9, 20), (4, 20), (4, 15)]):
        _poly(p, pts, close=False)
    p.save(); p.setBrush(_cur(p)); p.drawEllipse(QPointF(12, 12), 1.6, 1.6); p.restore()


@icon("save")
def _save(p):
    p.drawRoundedRect(QRectF(4, 4, 16, 16), 2.2, 2.2)
    p.drawRect(QRectF(8, 4, 7, 5))
    p.drawRoundedRect(QRectF(7.5, 13, 9, 7), 1, 1)


@icon("open")
def _open(p):
    _poly(p, [(3.5, 18.5), (3.5, 6), (9, 6), (11, 8.5), (19, 8.5), (19, 11)], close=False)
    _poly(p, [(3.5, 18.5), (6, 11), (21.5, 11), (19, 18.5)])


@icon("export")
def _export(p):
    _L(p, 12, 15, 12, 3.8)
    _poly(p, [(8, 7.5), (12, 3.5), (16, 7.5)], close=False)
    _poly(p, [(4.5, 13), (4.5, 19.5), (19.5, 19.5), (19.5, 13)], close=False)


@icon("layers")
def _layers(p):
    _poly(p, [(12, 3.5), (21, 8.5), (12, 13.5), (3, 8.5)])
    _poly(p, [(3, 12.3), (12, 17.3), (21, 12.3)], close=False)
    _poly(p, [(3, 16.1), (12, 21.1), (21, 16.1)], close=False)


@icon("eye")
def _eye(p):
    path = QPainterPath(QPointF(2.5, 12))
    path.quadTo(12, 3, 21.5, 12)
    path.quadTo(12, 21, 2.5, 12)
    p.drawPath(path)
    p.drawEllipse(QPointF(12, 12), 3, 3)


@icon("eye_off")
def _eye_off(p):
    _eye(p)
    _L(p, 4.5, 4.5, 19.5, 19.5)


@icon("lock")
def _lock(p):
    p.drawRoundedRect(QRectF(5.5, 11, 13, 9.5), 2, 2)
    path = QPainterPath(QPointF(8.5, 11))
    path.lineTo(8.5, 8)
    path.arcTo(QRectF(8.5, 4, 7, 8), 180, -180)
    path.lineTo(15.5, 11)
    p.drawPath(path)


@icon("unlock")
def _unlock(p):
    p.drawRoundedRect(QRectF(5.5, 11, 13, 9.5), 2, 2)
    path = QPainterPath(QPointF(8.5, 11))
    path.lineTo(8.5, 8)
    path.arcTo(QRectF(8.5, 4, 7, 8), 180, -150)
    p.drawPath(path)


@icon("plus")
def _plus(p):
    _L(p, 12, 5, 12, 19)
    _L(p, 5, 12, 19, 12)


@icon("minus")
def _minus(p):
    _L(p, 5, 12, 19, 12)


@icon("chev_l")
def _chl(p):
    _poly(p, [(14.5, 6), (8.5, 12), (14.5, 18)], close=False)


@icon("chev_r")
def _chr(p):
    _poly(p, [(9.5, 6), (15.5, 12), (9.5, 18)], close=False)


@icon("chev_u")
def _chu(p):
    _poly(p, [(6, 14.5), (12, 8.5), (18, 14.5)], close=False)


@icon("chev_d")
def _chd(p):
    _poly(p, [(6, 9.5), (12, 15.5), (18, 9.5)], close=False)


@icon("close")
def _close(p):
    _L(p, 6.5, 6.5, 17.5, 17.5)
    _L(p, 17.5, 6.5, 6.5, 17.5)


@icon("check")
def _check(p):
    _poly(p, [(5, 12.5), (10, 17.5), (19, 7)], close=False)


@icon("more")
def _more(p):
    for x in (6, 12, 18):
        p.save(); p.setPen(Qt.PenStyle.NoPen); p.setBrush(_cur(p)); p.drawEllipse(QPointF(x, 12), 1.6, 1.6); p.restore()


@icon("grip")
def _grip(p):
    p.save()
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(_cur(p))
    for x in (9, 15):
        for y in (6.5, 12, 17.5):
            p.drawEllipse(QPointF(x, y), 1.25, 1.25)
    p.restore()


@icon("copy")
def _copy(p):
    p.drawRoundedRect(QRectF(8.5, 8.5, 11.5, 11.5), 2, 2)
    _poly(p, [(15.5, 5.5), (15.5, 4), (4, 4), (4, 15.5), (5.5, 15.5)], close=False)


@icon("zoom_in")
def _zin(p):
    p.drawEllipse(QPointF(10.5, 10.5), 6.5, 6.5)
    _L(p, 15.5, 15.5, 20.5, 20.5)
    _L(p, 8, 10.5, 13, 10.5)
    _L(p, 10.5, 8, 10.5, 13)


@icon("zoom_out")
def _zout(p):
    p.drawEllipse(QPointF(10.5, 10.5), 6.5, 6.5)
    _L(p, 15.5, 15.5, 20.5, 20.5)
    _L(p, 8, 10.5, 13, 10.5)


@icon("fit")
def _fit(p):
    for pts in ([(4, 9), (4, 4), (9, 4)], [(15, 4), (20, 4), (20, 9)],
                [(20, 15), (20, 20), (15, 20)], [(9, 20), (4, 20), (4, 15)]):
        _poly(p, pts, close=False)
    p.drawRect(QRectF(9, 9, 6, 6))


@icon("settings")
def _settings(p):
    import math
    p.drawEllipse(QPointF(12, 12), 3, 3)
    p.drawEllipse(QPointF(12, 12), 6.6, 6.6)
    for i in range(8):
        a = i * math.pi / 4
        _L(p, 12 + 6.6 * math.cos(a), 12 + 6.6 * math.sin(a), 12 + 9 * math.cos(a), 12 + 9 * math.sin(a))


@icon("power")
def _power(p):
    _L(p, 12, 3.5, 12, 11)
    p.drawArc(QRectF(4.5, 5.5, 15, 15), 125 * 16, -290 * 16)


@icon("up")
def _up(p):
    _L(p, 12, 19, 12, 5)
    _poly(p, [(6.5, 10.5), (12, 5), (17.5, 10.5)], close=False)


@icon("down")
def _down(p):
    _L(p, 12, 5, 12, 19)
    _poly(p, [(6.5, 13.5), (12, 19), (17.5, 13.5)], close=False)


@icon("bold")
def _bold(p):
    _glyph(p, "B", True, False)


@icon("italic")
def _italic(p):
    _glyph(p, "I", False, True)


def _glyph(p, ch, bold, italic):
    f = QFont("Georgia" if italic else "Segoe UI")
    f.setPixelSize(19)
    f.setBold(bold)
    f.setItalic(italic)
    p.save()
    p.setFont(f)
    p.setPen(_cur(p))
    p.drawText(QRectF(0, 0, 24, 24), Qt.AlignmentFlag.AlignCenter, ch)
    p.restore()


def draw_icon(p: QPainter, name: str, rect: QRectF, color: QColor, stroke: float = 1.9) -> None:
    fn = _ICONS.get(name)
    if fn is None:
        return
    p.save()
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    side = min(rect.width(), rect.height())
    p.translate(rect.center().x() - side / 2, rect.center().y() - side / 2)
    p.scale(side / 24.0, side / 24.0)
    _COLOR["c"] = QColor(color)
    p.setPen(QPen(color, stroke, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                  Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    fn(p)
    p.restore()


def make_pixmap(name: str, size: int = 24, color: str | QColor = "#FFFFFF", dpr: float = 2.0) -> QPixmap:
    pm = QPixmap(int(size * dpr), int(size * dpr))
    pm.setDevicePixelRatio(dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    draw_icon(p, name, QRectF(0, 0, size, size), QColor(color))
    p.end()
    return pm


def make_icon(name: str, color: str | QColor = "#FFFFFF", size: int = 24) -> QIcon:
    return QIcon(make_pixmap(name, size, color))


def icon_names() -> list[str]:
    return sorted(_ICONS)
