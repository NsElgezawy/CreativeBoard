from PySide6.QtCore import QPointF, QRectF

from creativeboard.core.items import (Shape, Stroke, Text, item_from_dict, seg_distance,
                                      simplify_points, densify_points)


def P(x, y):
    return QPointF(x, y)


def test_seg_distance():
    assert seg_distance(P(5, 5), P(0, 0), P(10, 0)) == 5
    assert seg_distance(P(-3, 4), P(0, 0), P(10, 0)) == 5
    assert seg_distance(P(1, 1), P(0, 0), P(0, 0)) > 1.4


def test_simplify_keeps_shape_and_reduces():
    pts = [P(x, 0.01 * (x % 2)) for x in range(100)]
    out = simplify_points(pts, 0.35)
    assert out[0] == pts[0] and out[-1] == pts[-1]
    assert len(out) < 10


def test_densify():
    out = densify_points([P(0, 0), P(10, 0)], 2.5)
    assert len(out) == 5
    assert out[-1] == P(10, 0)


def test_stroke_bounds_hit_translate():
    s = Stroke([P(0, 0), P(100, 0)], width=10)
    assert s.bounds().contains(P(50, 0))
    assert s.hit_test(P(50, 4), 0)
    assert not s.hit_test(P(50, 30), 3)
    s.translate(10, 20)
    assert s.hit_test(P(60, 20), 1)
    assert not s.hit_test(P(60, 0), 1)


def test_stroke_single_point_hit():
    s = Stroke([P(5, 5)], width=10)
    assert s.hit_test(P(7, 5), 0)
    assert not s.hit_test(P(30, 5), 0)


def test_stroke_resize_maps_geometry():
    s = Stroke([P(0, 0), P(10, 10)], width=2)
    s.resize(QRectF(0, 0, 10, 10), QRectF(0, 0, 20, 40))
    assert s.points[1] == P(20, 40)


def test_shape_hit_outline_vs_fill():
    r = Shape("rect", P(0, 0), P(100, 100), width=4)
    assert r.hit_test(P(0, 50), 2)
    assert not r.hit_test(P(50, 50), 2)  # hollow
    r.fill = "#ff0000"
    assert r.hit_test(P(50, 50), 2)


def test_shape_kinds_geometry():
    for kind in ("line", "arrow", "rect", "ellipse", "triangle", "diamond"):
        s = Shape(kind, P(10, 10), P(110, 60), width=3)
        assert not s.bounds().isEmpty()
        assert s.hit_test(P(10, 10), 5) or kind in ("triangle", "diamond", "ellipse")
    e = Shape("ellipse", P(0, 0), P(100, 50), width=2)
    assert e.hit_test(P(50, 0), 2)
    assert not e.hit_test(P(0, 0), 1)  # corner is outside the ellipse


def test_arrow_head_geometry():
    a = Shape("arrow", P(0, 0), P(100, 0), width=4)
    start, shaft_end, head = a.arrow_geometry()
    assert head[0] == P(100, 0)
    assert shaft_end.x() < 100
    assert abs(head[1].y() + head[2].y()) < 1e-6  # symmetric around the axis


def test_text_layout_and_scale():
    t = Text(P(10, 10), "Hello\nWorld", size=40)
    b = t.geometry_bounds()
    assert b.width() > 0 and b.height() > 0
    t2 = Text(P(10, 10), "Hello\nWorld", size=80)
    assert abs(t2.geometry_bounds().height() - 2 * b.height()) < 1.0
    assert t.hit_test(P(12, 12), 0)


def test_text_resize_scales_font():
    t = Text(P(0, 0), "Hi", size=20)
    old = t.bounds()
    new = QRectF(old.left(), old.top(), old.width() * 2, old.height() * 2)
    t.resize(old, new)
    assert 39 < t.size < 41


def test_serialisation_roundtrip_all_kinds():
    items = [Stroke([P(1, 2), P(3, 4), P(5, 9)], True, color="#112233", width=7, opacity=0.4),
             Shape("arrow", P(1, 1), P(9, 9), fill=None, color="#ff0000"),
             Shape("rect", P(1, 1), P(9, 9), fill="#00ff00"),
             Text(P(3, 3), "café 你好", size=33, bold=True, italic=True)]
    for it in items:
        d = it.to_dict()
        again = item_from_dict(d)
        assert again.to_dict() == d
        assert again.id == it.id


def test_clone_gets_new_id():
    s = Stroke([P(0, 0), P(5, 5)])
    c = s.clone()
    assert c.id != s.id and c.points == s.points and c.points is not s.points


def test_apply_state_restores():
    s = Shape("rect", P(0, 0), P(10, 10), color="#ff0000", width=2)
    before = s.state()
    s.translate(5, 5)
    s.set_style(color="#00ff00", width=9)
    s.apply_state(before)
    assert s.state() == before


def test_eraser_split_stroke():
    s = Stroke([P(x, 0) for x in range(0, 101, 5)], width=4)
    parts = s.split_by_circle(P(50, 0), 8)
    assert parts is not None and len(parts) == 2
    assert max(p.x() for p in parts[0].points) < 50 < min(p.x() for p in parts[1].points)
    assert s.split_by_circle(P(50, 80), 8) is None
    tiny = Stroke([P(0, 0), P(3, 0)], width=2)
    assert tiny.split_by_circle(P(1, 0), 10) == []
