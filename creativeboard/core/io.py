"""Project files and exports (PNG / JPG / SVG / PDF)."""
from __future__ import annotations

import json
import os
import tempfile

from PySide6.QtCore import QMarginsF, QSizeF
from PySide6.QtGui import QColor, QImage, QPageLayout, QPageSize, QPainter, QPdfWriter

from .document import Document
from .render import paint_layers, render_image, setup_quality
from .svg import document_to_svg

PROJECT_EXT = ".cbp"


class ProjectError(Exception):
    pass


def _atomic_write(path: str, data: bytes) -> None:
    folder = os.path.dirname(os.path.abspath(path)) or "."
    os.makedirs(folder, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=folder, suffix=".tmp")
    try:
        with os.fdopen(fd, "wb") as f:
            f.write(data)
        os.replace(tmp, path)
    except Exception:
        if os.path.exists(tmp):
            os.remove(tmp)
        raise


def save_project(doc: Document, path: str) -> None:
    if not path.lower().endswith(PROJECT_EXT):
        path += PROJECT_EXT
    data = json.dumps(doc.to_dict(), separators=(",", ":")).encode("utf-8")
    _atomic_write(path, data)
    doc.path = path
    doc.mark_saved()


def load_project(path: str) -> Document:
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        doc = Document.from_dict(data)
    except (OSError, ValueError, KeyError, TypeError, AttributeError, IndexError) as e:
        raise ProjectError(f"Could not open '{os.path.basename(path)}': {e}") from e
    doc.path = path
    return doc


def export_png(doc: Document, path: str, scale: float = 1.0, transparent: bool = False) -> None:
    img = render_image(doc, scale=scale, transparent=transparent)
    if not img.save(path, "PNG"):
        raise OSError(f"Could not write {path}")


def export_jpg(doc: Document, path: str, scale: float = 1.0, quality: int = 92) -> None:
    img = render_image(doc, scale=scale, transparent=False)
    flat = QImage(img.size(), QImage.Format.Format_RGB32)
    flat.fill(QColor("#FFFFFF"))
    p = QPainter(flat)
    p.drawImage(0, 0, img)
    p.end()
    if not flat.save(path, "JPG", quality):
        raise OSError(f"Could not write {path}")


def export_svg(doc: Document, path: str) -> None:
    _atomic_write(path, document_to_svg(doc).encode("utf-8"))


def export_pdf(doc: Document, path: str) -> None:
    """Vector PDF, page sized exactly to the canvas (1 px = 1/96 in)."""
    folder = os.path.dirname(os.path.abspath(path)) or "."
    os.makedirs(folder, exist_ok=True)
    writer = QPdfWriter(path)
    writer.setResolution(96)
    writer.setTitle("CreativeBoard drawing")
    writer.setCreator("CreativeBoard")
    mm = QSizeF(doc.page_width * 25.4 / 96.0, doc.page_height * 25.4 / 96.0)
    writer.setPageLayout(QPageLayout(QPageSize(mm, QPageSize.Unit.Millimeter),
                                     QPageLayout.Orientation.Portrait, QMarginsF(0, 0, 0, 0)))
    p = QPainter(writer)
    if not p.isActive():
        raise OSError(f"Could not write {path}")
    setup_quality(p)
    p.setClipRect(doc.page_rect)
    if doc.background:
        p.fillRect(doc.page_rect, QColor(doc.background))
    if doc.background_image is not None:
        p.drawPixmap(doc.page_rect.toRect(), doc.background_image)
    paint_layers(doc, p, doc.page_rect)
    p.end()


EXPORTERS = {
    ".png": export_png,
    ".jpg": export_jpg,
    ".jpeg": export_jpg,
    ".svg": export_svg,
    ".pdf": export_pdf,
}


def export_any(doc: Document, path: str, **kw) -> None:
    ext = os.path.splitext(path)[1].lower()
    fn = EXPORTERS.get(ext)
    if fn is None:
        raise ValueError(f"Unsupported export format: {ext or '(none)'}")
    if fn in (export_svg, export_pdf):
        kw = {}
    fn(doc, path, **kw)
