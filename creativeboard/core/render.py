"""Rendering a document to a QPainter / QImage."""
from __future__ import annotations

from PySide6.QtCore import QRectF, Qt
from PySide6.QtGui import QColor, QImage, QPainter

from .document import Document


def paint_layers(doc: Document, p: QPainter, visible_rect: QRectF | None = None,
                 exclude: set[int] | None = None) -> None:
    """Paint all visible layers (bottom -> top) in document coordinates."""
    for layer in doc.layers:
        if not layer.visible or layer.opacity <= 0:
            continue
        base = p.opacity()
        p.setOpacity(base * layer.opacity)
        for item in layer.items:
            if exclude and id(item) in exclude:
                continue
            if visible_rect is not None and not visible_rect.intersects(item.bounds()):
                continue
            item.paint(p)
        p.setOpacity(base)


def paint_page(doc: Document, p: QPainter, background: bool = True) -> None:
    """Paint the page background plus content, clipped to the page."""
    p.save()
    p.setClipRect(doc.page_rect)
    if background and doc.background:
        p.fillRect(doc.page_rect, QColor(doc.background))
    if background and doc.background_image is not None:
        p.drawPixmap(doc.page_rect.toRect(), doc.background_image)
    paint_layers(doc, p, doc.page_rect)
    p.restore()


def setup_quality(p: QPainter) -> None:
    p.setRenderHint(QPainter.RenderHint.Antialiasing, True)
    p.setRenderHint(QPainter.RenderHint.TextAntialiasing, True)
    p.setRenderHint(QPainter.RenderHint.SmoothPixmapTransform, True)


def render_image(doc: Document, scale: float = 1.0, transparent: bool = False,
                 rect: QRectF | None = None, clip_to_page: bool = True) -> QImage:
    """Rasterise *rect* (default: the page) at *scale*."""
    rect = rect or doc.page_rect
    w = max(1, int(round(rect.width() * scale)))
    h = max(1, int(round(rect.height() * scale)))
    img = QImage(w, h, QImage.Format.Format_ARGB32_Premultiplied)
    img.fill(Qt.GlobalColor.transparent)
    p = QPainter(img)
    setup_quality(p)
    p.scale(scale, scale)
    p.translate(-rect.topLeft())
    if not transparent and doc.background:
        p.fillRect(rect, QColor(doc.background))
    if not transparent and doc.background_image is not None:
        p.drawPixmap(doc.page_rect.toRect(), doc.background_image)
    if clip_to_page:
        p.setClipRect(doc.page_rect.intersected(rect))
    paint_layers(doc, p, rect)
    p.end()
    return img
