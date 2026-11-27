import math
import time

from PySide6.QtCore import QPointF
from PySide6.QtTest import QTest

from creativeboard.core import io as cbio
from creativeboard.core.items import Shape, Stroke
from tests.helpers import drag, make_surface


def _big_doc(surface, n=1500, pts=60):
    items = []
    for i in range(n):
        x, y = (i * 37) % 700, (i * 53) % 500
        items.append(Stroke([QPointF(x + k * 2, y + 20 * math.sin(k / 4)) for k in range(pts)], width=3))
    surface.doc.add_items(items)
    return items


def test_large_document_render_and_save_are_fast(tmp_path):
    s = make_surface()
    _big_doc(s)
    t = time.perf_counter()
    s.invalidate()
    s.grab()
    assert time.perf_counter() - t < 2.5          # 1500 strokes x 60 points, full re-render
    t = time.perf_counter()
    cbio.save_project(s.doc, str(tmp_path / "big.cbp"))
    loaded = cbio.load_project(str(tmp_path / "big.cbp"))
    assert time.perf_counter() - t < 3.0 and loaded.item_count() == 1500


def test_drawing_on_large_document_does_not_rerender_everything():
    s = make_surface()
    _big_doc(s)
    s.grab()                                       # warm the cache
    s.tools.tool = "pen"
    t = time.perf_counter()
    drag(s, [(100 + i * 4, 300 + 30 * math.sin(i / 5)) for i in range(150)])
    elapsed = time.perf_counter() - t
    assert elapsed < 2.0
    assert s.doc.item_count() == 1501


def test_hit_test_and_marquee_scale():
    s = make_surface()
    _big_doc(s, n=1500)
    t = time.perf_counter()
    for i in range(200):
        s.doc.hit_test(QPointF(i * 3, i * 2))
    assert time.perf_counter() - t < 1.5


def test_long_freehand_stroke_is_simplified():
    s = make_surface()
    s.tools.tool = "pen"
    drag(s, [(50 + i * 0.5, 100 + (i % 3) * 0.1) for i in range(1200)])
    st = s.doc.all_items()[0]
    assert len(st.points) < 120                    # near-straight path collapses
