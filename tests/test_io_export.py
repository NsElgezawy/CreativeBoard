import json
import os
import xml.etree.ElementTree as ET

import pytest
from PySide6.QtCore import QPointF
from PySide6.QtGui import QColor, QImage

from creativeboard.core import io as cbio
from creativeboard.core.document import Document
from creativeboard.core.items import Shape, Stroke, Text
from creativeboard.core.render import render_image
from creativeboard.core.svg import document_to_svg


def P(x, y):
    return QPointF(x, y)


@pytest.fixture
def doc():
    d = Document(400, 300, "#FFFFFF")
    d.add_item(Shape("rect", P(20, 20), P(120, 100), fill="#ff0000", color="#000000", width=4))
    d.add_item(Stroke([P(10, 200), P(100, 220), P(200, 190)], color="#0000ff", width=6))
    top = d.add_layer("Notes")
    d.add_item(Text(P(150, 50), "Hello <CB> & co", size=30, color="#00aa00"), top)
    d.add_item(Shape("arrow", P(250, 250), P(380, 150), color="#222222", width=5), top)
    d.add_item(Stroke([P(300, 20), P(380, 25)], highlighter=True, color="#ffee00", width=20,
                      opacity=0.4), top)
    return d


def test_project_roundtrip(tmp_path, doc):
    path = str(tmp_path / "work.cbp")
    cbio.save_project(doc, path)
    assert os.path.exists(path) and not doc.modified and doc.path == path
    loaded = cbio.load_project(path)
    assert loaded.to_dict() == doc.to_dict()
    assert [l.name for l in loaded.layers] == ["Layer 1", "Notes"]
    assert loaded.page_width == 400


def test_save_appends_extension_and_is_atomic(tmp_path, doc):
    cbio.save_project(doc, str(tmp_path / "noext"))
    assert (tmp_path / "noext.cbp").exists()
    assert not list(tmp_path.glob("*.tmp"))


def test_load_errors(tmp_path):
    bad = tmp_path / "bad.cbp"
    bad.write_text("{not json")
    with pytest.raises(cbio.ProjectError):
        cbio.load_project(str(bad))
    wrong = tmp_path / "wrong.cbp"
    wrong.write_text(json.dumps({"format": "x"}))
    with pytest.raises(cbio.ProjectError):
        cbio.load_project(str(wrong))
    with pytest.raises(cbio.ProjectError):
        cbio.load_project(str(tmp_path / "missing.cbp"))


def test_load_malformed_structure_raises_project_error(tmp_path):
    for i, payload in enumerate((
        {"format": "creativeboard", "layers": "not-a-list"},
        {"format": "creativeboard", "page": []},
        {"format": "creativeboard", "layers": [{"items": "not-a-list"}]},
    )):
        p = tmp_path / f"malformed{i}.cbp"
        p.write_text(json.dumps(payload))
        with pytest.raises(cbio.ProjectError):
            cbio.load_project(str(p))


def test_render_pixels(doc):
    img = render_image(doc)
    assert (img.width(), img.height()) == (400, 300)
    assert QColor(img.pixel(70, 60)).name() == "#ff0000"       # filled rect
    assert QColor(img.pixel(390, 290)).name() == "#ffffff"     # background


def test_render_scale_and_transparency(doc):
    img = render_image(doc, scale=2.0, transparent=True)
    assert (img.width(), img.height()) == (800, 600)
    assert QColor.fromRgba(img.pixel(790, 590)).alpha() == 0
    assert QColor.fromRgba(img.pixel(140, 120)).alpha() == 255


def test_hidden_layer_not_rendered(doc):
    doc.set_layer_props(doc.layers[1], visible=False)
    img = render_image(doc)
    assert QColor(img.pixel(300, 22)).name() == "#ffffff"


def test_layer_opacity_blends(doc):
    doc.set_layer_props(doc.layers[0], opacity=0.5)
    c = QColor(render_image(doc).pixel(70, 60))
    assert c.red() == 255 and 100 < c.green() < 160


def test_export_png(tmp_path, doc):
    p = str(tmp_path / "a.png")
    cbio.export_png(doc, p)
    img = QImage(p)
    assert (img.width(), img.height()) == (400, 300)
    cbio.export_png(doc, str(tmp_path / "t.png"), transparent=True)
    assert QImage(str(tmp_path / "t.png")).hasAlphaChannel()


def test_export_jpg(tmp_path, doc):
    p = str(tmp_path / "a.jpg")
    cbio.export_any(doc, p)
    assert QImage(p).width() == 400


def test_export_svg_is_valid_and_complete(tmp_path, doc):
    p = str(tmp_path / "a.svg")
    cbio.export_svg(doc, p)
    root = ET.parse(p).getroot()
    ns = "{http://www.w3.org/2000/svg}"
    assert root.tag == ns + "svg" and root.get("width") == "400"
    groups = [g for g in root.iter(ns + "g") if g.get("data-name")]
    assert [g.get("data-name") for g in groups] == ["Layer 1", "Notes"]
    tags = {e.tag.replace(ns, "") for e in root.iter()}
    assert {"rect", "path", "text", "line", "polygon"} <= tags
    text = next(root.iter(ns + "text"))
    assert "Hello <CB> & co" in "".join(text.itertext())  # escaped correctly


def test_svg_skips_hidden_layers_and_handles_empty():
    d = Document(100, 100, None)
    d.layers[0].visible = False
    d.add_item(Stroke([P(1, 1), P(5, 5)]))
    svg = document_to_svg(d)
    ET.fromstring(svg)
    assert "data-name" not in svg and "<path d=" not in svg


def test_svg_all_shape_kinds_parse():
    d = Document(200, 200)
    for k in ("line", "arrow", "rect", "ellipse", "triangle", "diamond"):
        d.add_item(Shape(k, P(10, 10), P(150, 90), fill="#abcdef" if k in ("rect", "ellipse") else None))
    d.add_item(Stroke([P(5, 5)]))
    root = ET.fromstring(document_to_svg(d))
    assert len(list(root.iter())) > 10


def test_export_pdf(tmp_path, doc):
    p = str(tmp_path / "a.pdf")
    cbio.export_pdf(doc, p)
    data = open(p, "rb").read()
    assert data.startswith(b"%PDF") and data.rstrip().endswith(b"%%EOF")
    assert data.count(b"/Type /Page\n") + data.count(b"/Type /Page ") >= 1 or b"/Page" in data
    # page is ~400x300 css px = ~300x225 pt
    import re
    m = re.search(rb"/MediaBox\s*\[\s*0\s+0\s+([\d.]+)\s+([\d.]+)", data)
    assert m and abs(float(m.group(1)) - 300) < 3 and abs(float(m.group(2)) - 225) < 3


def test_export_any_rejects_unknown(tmp_path, doc):
    with pytest.raises(ValueError):
        cbio.export_any(doc, str(tmp_path / "x.bmpx"))
