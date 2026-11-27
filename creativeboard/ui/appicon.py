"""The application icon, drawn in code (also used to generate the .ico at build time)."""
from __future__ import annotations

from PySide6.QtCore import QPointF, QRectF, Qt
from PySide6.QtGui import (QColor, QIcon, QImage, QLinearGradient, QPainter, QPainterPath, QPen,
                           QPixmap)


def render_app_icon(size: int = 256) -> QImage:
    img = QImage(size, size, QImage.Format.Format_ARGB32)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    s = size / 256.0
    p.scale(s, s)
    g = QLinearGradient(0, 0, 256, 256)
    g.setColorAt(0, QColor("#7C9BFF"))
    g.setColorAt(1, QColor("#5B3FD9"))
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(g)
    p.drawRoundedRect(QRectF(8, 8, 240, 240), 58, 58)
    # a confident ink stroke + arrow head
    path = QPainterPath(QPointF(62, 170))
    path.cubicTo(88, 80, 128, 70, 142, 118)
    path.cubicTo(154, 160, 186, 150, 196, 92)
    p.setPen(QPen(QColor("white"), 24, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap, Qt.PenJoinStyle.RoundJoin))
    p.setBrush(Qt.BrushStyle.NoBrush)
    p.drawPath(path)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#FFD54A"))
    p.drawEllipse(QPointF(196, 92), 17, 17)
    p.end()
    return img


def make_app_icon() -> QIcon:
    icon = QIcon()
    for sz in (16, 24, 32, 48, 64, 128, 256):
        icon.addPixmap(QPixmap.fromImage(render_app_icon(sz)))
    return icon
