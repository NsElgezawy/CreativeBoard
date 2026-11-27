"""Clean, hand-written SVG export (no Qt generator quirks)."""
from __future__ import annotations

from xml.sax.saxutils import escape, quoteattr

from PySide6.QtCore import QPointF

from .document import Document
from PySide6.QtGui import QColor

from .items import Item, Shape, Stroke, Text


def _f(v: float) -> str:
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return s if s not in ("", "-0") else "0"


def _pt(p: QPointF) -> str:
    return f"{_f(p.x())} {_f(p.y())}"


def _stroke_path_d(pts: list[QPointF]) -> str:
    n = len(pts)
    d = [f"M{_pt(pts[0])}"]
    if n == 2:
        d.append(f"L{_pt(pts[1])}")
    elif n > 2:
        for i in range(1, n - 1):
            mid = QPointF((pts[i].x() + pts[i + 1].x()) / 2, (pts[i].y() + pts[i + 1].y()) / 2)
            d.append(f"Q{_pt(pts[i])} {_pt(mid)}")
        d.append(f"L{_pt(pts[-1])}")
    return " ".join(d)


def _op(item: Item) -> str:
    return f' opacity="{_f(item.opacity)}"' if item.opacity < 0.999 else ""


def _fill_attrs(fill: str | None) -> str:
    if not fill:
        return 'fill="none"'
    q = QColor(fill)
    attrs = f'fill="{q.name(QColor.NameFormat.HexRgb)}"'
    if q.alpha() < 255:
        attrs += f' fill-opacity="{_f(q.alphaF())}"'
    return attrs


def item_to_svg(item: Item) -> str:
    col = item.color
    if isinstance(item, Stroke):
        if not item.points:
            return ""
        if len(item.points) == 1:
            c = item.points[0]
            return (f'<circle cx="{_f(c.x())}" cy="{_f(c.y())}" r="{_f(item.width / 2)}" '
                    f'fill="{col}"{_op(item)}/>')
        cap = "butt" if item.highlighter else "round"
        return (f'<path d="{_stroke_path_d(item.points)}" fill="none" stroke="{col}" '
                f'stroke-width="{_f(item.width)}" stroke-linecap="{cap}" '
                f'stroke-linejoin="round"{_op(item)}/>')
    if isinstance(item, Shape):
        sw = _f(item.width)
        common = f'stroke="{col}" stroke-width="{sw}" stroke-linejoin="round" stroke-linecap="round"'
        fill = _fill_attrs(item.fill)
        if item.shape == "line":
            return (f'<line x1="{_f(item.p1.x())}" y1="{_f(item.p1.y())}" x2="{_f(item.p2.x())}" '
                    f'y2="{_f(item.p2.y())}" {common}{_op(item)}/>')
        if item.shape == "arrow":
            a, shaft_end, head = item.arrow_geometry()
            out = [f'<g{_op(item)}>',
                   f'<line x1="{_f(a.x())}" y1="{_f(a.y())}" x2="{_f(shaft_end.x())}" '
                   f'y2="{_f(shaft_end.y())}" {common}/>']
            if head:
                pts = " ".join(f"{_f(q.x())},{_f(q.y())}" for q in head)
                out.append(f'<polygon points="{pts}" fill="{col}" stroke="{col}" '
                           f'stroke-width="{_f(max(1.0, item.width * 0.35))}" stroke-linejoin="round"/>')
            out.append("</g>")
            return "".join(out)
        r = item.rect()
        if item.shape == "rect":
            return (f'<rect x="{_f(r.x())}" y="{_f(r.y())}" width="{_f(r.width())}" '
                    f'height="{_f(r.height())}" {fill} {common}{_op(item)}/>')
        if item.shape == "ellipse":
            c = r.center()
            return (f'<ellipse cx="{_f(c.x())}" cy="{_f(c.y())}" rx="{_f(r.width() / 2)}" '
                    f'ry="{_f(r.height() / 2)}" {fill} {common}{_op(item)}/>')
        pts = " ".join(f"{_f(q.x())},{_f(q.y())}" for q in item.polygon_points())
        return f'<polygon points="{pts}" {fill} {common}{_op(item)}/>'
    if isinstance(item, Text):
        if not item.text:
            return ""
        asc, lh = item.line_metrics()
        style = f"font-family:{item.family},'Segoe UI',Arial,sans-serif;font-size:{_f(item.size)}px;"
        if item.bold:
            style += "font-weight:bold;"
        if item.italic:
            style += "font-style:italic;"
        spans = []
        for i, line in enumerate(item.text.split("\n")):
            y = item.pos.y() + asc + i * lh
            spans.append(f'<tspan x="{_f(item.pos.x())}" y="{_f(y)}">{escape(line) or " "}</tspan>')
        return (f'<text fill="{col}" style={quoteattr(style)} xml:space="preserve"{_op(item)}>'
                + "".join(spans) + "</text>")
    return ""


def document_to_svg(doc: Document, with_background: bool = True) -> str:
    w, h = doc.page_width, doc.page_height
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
           f'viewBox="0 0 {w} {h}">',
           '<title>CreativeBoard drawing</title>',
           f'<defs><clipPath id="page"><rect width="{w}" height="{h}"/></clipPath></defs>']
    if with_background and doc.background:
        out.append(f'<rect width="{w}" height="{h}" fill="{doc.background}"/>')
    out.append('<g clip-path="url(#page)">')
    for layer in doc.layers:
        if not layer.visible:
            continue
        op = f' opacity="{_f(layer.opacity)}"' if layer.opacity < 0.999 else ""
        out.append(f'<g id={quoteattr("layer-" + layer.id)} data-name={quoteattr(layer.name)}{op}>')
        for item in layer.items:
            s = item_to_svg(item)
            if s:
                out.append(s)
        out.append("</g>")
    out.append("</g></svg>")
    return "\n".join(out)
