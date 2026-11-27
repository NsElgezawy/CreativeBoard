import pytest
from PySide6.QtCore import QPoint, QPointF, QRectF, Qt
from PySide6.QtGui import QColor
from PySide6.QtTest import QTest

from creativeboard.core.items import Shape, Stroke, Text
from tests.helpers import P, drag, key, line_pts, make_surface

CTRL = Qt.KeyboardModifier.ControlModifier
SHIFT = Qt.KeyboardModifier.ShiftModifier


@pytest.fixture
def s():
    surf = make_surface()
    yield surf
    surf.close()


def test_pen_draws_stroke_with_tool_settings(s):
    s.tools.tool = "pen"
    s.tools.color = "#112233"
    s.tools.width = 6
    drag(s, line_pts(100, 100, 300, 200))
    items = s.doc.all_items()
    assert len(items) == 1 and isinstance(items[0], Stroke)
    st = items[0]
    assert st.color == "#112233" and st.width == 6 and not st.highlighter
    assert st.bounds().contains(QPointF(200, 150))
    s.doc.undo()
    assert s.doc.item_count() == 0


def test_pen_click_makes_dot(s):
    s.tools.tool = "pen"
    QTest.mouseClick(s, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, P(50, 50))
    assert s.doc.item_count() == 1 and len(s.doc.all_items()[0].points) == 1


def test_pen_shift_draws_straight_line(s):
    s.tools.tool = "pen"
    pts = [(100, 100), (150, 160), (200, 105), (300, 100)]
    drag(s, pts, mods=SHIFT)
    st = s.doc.all_items()[0]
    assert len(st.points) == 2 and st.points[1].x() == 300


def test_highlighter_translucent_and_wide(s):
    s.tools.tool = "highlighter"
    drag(s, line_pts(100, 300, 400, 300))
    st = s.doc.all_items()[0]
    assert st.highlighter and st.opacity < 0.6 and st.width >= 10


def test_per_tool_colour_memory(s):
    s.tools.tool = "pen"
    s.tools.color = "#00ff00"
    s.tools.tool = "highlighter"
    assert s.tools.color == "#fdd835"
    s.tools.color = "#ff00ff"
    s.tools.tool = "pen"
    assert s.tools.color == "#00ff00"


@pytest.mark.parametrize("tool", ["line", "arrow", "rect", "ellipse", "triangle", "diamond"])
def test_shape_tools_create_shapes(s, tool):
    s.tools.tool = tool
    drag(s, [(100, 100), (200, 150), (300, 250)])
    it = s.doc.all_items()[0]
    assert isinstance(it, Shape) and it.shape == tool
    assert it.p1 == QPointF(100, 100) and it.p2 == QPointF(300, 250)


def test_tiny_drag_does_not_create_shape(s):
    s.tools.tool = "rect"
    drag(s, [(100, 100), (101, 101)])
    assert s.doc.item_count() == 0


def test_shape_shift_makes_square_and_alt_centres(s):
    s.tools.tool = "rect"
    drag(s, [(100, 100), (300, 180)], mods=SHIFT)
    it = s.doc.all_items()[0]
    assert abs(it.rect().width() - it.rect().height()) < 1e-6
    s.doc.clear_all()
    drag(s, [(300, 300), (350, 340)], mods=Qt.KeyboardModifier.AltModifier)
    r = s.doc.all_items()[0].rect()
    assert r.center() == QPointF(300, 300)


def test_arrow_shift_snaps_angle(s):
    s.tools.tool = "arrow"
    drag(s, [(100, 100), (300, 108)], mods=SHIFT)
    it = s.doc.all_items()[0]
    assert abs(it.p2.y() - 100) < 1e-6


def test_fill_modes(s):
    s.tools.tool = "rect"
    s.tools.color = "#336699"
    s.tools.set_fill_mode("tint")
    drag(s, [(10, 10), (100, 100)])
    s.tools.set_fill_mode("solid")
    drag(s, [(200, 10), (300, 100)])
    a, b = s.doc.all_items()
    assert QColor(a.fill).alpha() < 255 and b.fill == "#336699"


def test_eraser_splits_stroke_and_undoes_as_one(s):
    s.tools.tool = "pen"
    drag(s, line_pts(100, 200, 500, 200, 40))
    assert s.doc.item_count() == 1
    s.tools.tool = "eraser"
    s.tools.width = 30
    drag(s, [(300, 180), (300, 200), (300, 220)])
    items = s.doc.all_items()
    assert len(items) == 2
    assert max(p.x() for p in items[0].points) < 300 < min(p.x() for p in items[1].points)
    s.doc.undo()
    assert s.doc.item_count() == 1
    s.doc.redo()
    assert s.doc.item_count() == 2


def test_eraser_ctrl_removes_whole_object(s):
    s.tools.tool = "pen"
    drag(s, line_pts(100, 200, 500, 200, 40))
    s.tools.tool = "eraser"
    s.tools.width = 20
    drag(s, [(300, 200), (302, 200)], mods=CTRL)
    assert s.doc.item_count() == 0


def test_eraser_removes_shapes_and_only_on_active_layer(s):
    s.tools.tool = "rect"
    drag(s, [(100, 100), (200, 200)])
    other = s.doc.add_layer()
    s.tools.tool = "eraser"
    s.tools.width = 40
    drag(s, [(100, 150), (100, 152)])
    assert s.doc.item_count() == 1          # shape lives on layer 1, active layer is 2
    s.doc.set_active(0)
    drag(s, [(100, 150), (100, 152)])
    assert s.doc.item_count() == 0


def test_cannot_draw_on_locked_layer(s):
    msgs = []
    s.message.connect(msgs.append)
    s.doc.set_layer_props(s.doc.layers[0], locked=True)
    s.tools.tool = "pen"
    drag(s, line_pts(10, 10, 100, 100))
    assert s.doc.item_count() == 0 and msgs and "locked" in msgs[0]


def test_select_click_marquee_and_delete(s):
    s.tools.tool = "rect"
    drag(s, [(100, 100), (200, 200)])
    drag(s, [(300, 100), (400, 200)])
    s.tools.tool = "select"
    drag(s, [(100, 150), (100, 150)])
    assert len(s.selection) == 1
    drag(s, [(50, 50), (450, 250)])
    assert len(s.selection) == 2
    key(s, Qt.Key.Key_Delete)
    assert s.doc.item_count() == 0
    s.doc.undo()
    assert s.doc.item_count() == 2


def test_select_shift_adds_and_toggles(s):
    s.tools.tool = "rect"
    drag(s, [(100, 100), (200, 200)])
    drag(s, [(300, 100), (400, 200)])
    s.tools.tool = "select"
    drag(s, [(100, 150), (100, 150)])
    drag(s, [(300, 150), (300, 150)], mods=SHIFT)
    assert len(s.selection) == 2
    drag(s, [(300, 150), (300, 150)], mods=SHIFT)
    assert len(s.selection) == 1


def test_move_selection_is_undoable(s):
    s.tools.tool = "rect"
    drag(s, [(100, 100), (200, 200)])
    s.tools.tool = "select"
    drag(s, [(100, 150), (160, 190), (220, 250)])
    it = s.doc.all_items()[0]
    assert it.p1 == QPointF(220, 200) or abs(it.p1.x() - 220) < 1e-6
    assert abs(it.p1.y() - 200) < 1e-6
    s.doc.undo()
    assert it.p1 == QPointF(100, 100)


def test_resize_with_handle(s):
    s.tools.tool = "rect"
    s.tools.width = 2
    drag(s, [(100, 100), (200, 200)])
    s.tools.tool = "select"
    drag(s, [(100, 150), (100, 150)])
    b = s.selection_bounds()
    drag(s, [(b.right(), b.bottom()), (b.right() + 50, b.bottom() + 100)])
    r = s.doc.all_items()[0].rect()
    assert abs(r.width() - 150) < 3 and abs(r.height() - 200) < 3
    s.doc.undo()
    assert s.doc.all_items()[0].rect() == QRectF(100, 100, 100, 100)


def test_resize_corner_shift_keeps_aspect(s):
    s.tools.tool = "rect"
    s.tools.width = 2
    drag(s, [(100, 100), (200, 150)])
    s.tools.tool = "select"
    drag(s, [(100, 125), (100, 125)])
    b = s.selection_bounds()
    drag(s, [(b.right(), b.bottom()), (b.right() + 100, b.bottom() + 5)], mods=SHIFT)
    r = s.doc.all_items()[0].rect()
    assert abs(r.width() / r.height() - 2.0) < 0.1


def test_locked_layer_blocks_move(s):
    s.tools.tool = "rect"
    drag(s, [(100, 100), (200, 200)])
    s.tools.tool = "select"
    drag(s, [(100, 150), (100, 150)])
    s.doc.set_layer_props(s.doc.layers[0], locked=True)
    drag(s, [(100, 150), (200, 250)])
    assert s.doc.all_items()[0].p1 == QPointF(100, 100)


def test_keyboard_shortcuts_switch_tools_and_colours(s):
    for k, name in [(Qt.Key.Key_P, "pen"), (Qt.Key.Key_H, "highlighter"), (Qt.Key.Key_E, "eraser"),
                    (Qt.Key.Key_R, "rect"), (Qt.Key.Key_A, "arrow"), (Qt.Key.Key_T, "text"),
                    (Qt.Key.Key_V, "select"), (Qt.Key.Key_O, "ellipse"), (Qt.Key.Key_L, "line")]:
        key(s, k)
        assert s.tools.tool == name
    key(s, Qt.Key.Key_P)
    key(s, Qt.Key.Key_3)
    assert s.tools.color == "#fdd835"


def test_undo_redo_keys(s):
    s.tools.tool = "pen"
    drag(s, line_pts(10, 10, 200, 200))
    key(s, Qt.Key.Key_Z, CTRL)
    assert s.doc.item_count() == 0
    key(s, Qt.Key.Key_Y, CTRL)
    assert s.doc.item_count() == 1
    key(s, Qt.Key.Key_Z, CTRL)
    key(s, Qt.Key.Key_Z, CTRL | SHIFT)
    assert s.doc.item_count() == 1


def test_copy_paste_duplicate_cut(s):
    s.tools.tool = "rect"
    drag(s, [(100, 100), (200, 200)])
    s.tools.tool = "select"
    drag(s, [(100, 150), (100, 150)])
    key(s, Qt.Key.Key_D, CTRL)
    assert s.doc.item_count() == 2 and len(s.selection) == 1
    assert s.selection[0].p1 == QPointF(120, 120)
    key(s, Qt.Key.Key_C, CTRL)
    key(s, Qt.Key.Key_V, CTRL)
    key(s, Qt.Key.Key_V, CTRL)
    assert s.doc.item_count() == 4
    a, b = s.doc.all_items()[-2:]
    assert a.id != b.id and a.p1 != b.p1
    key(s, Qt.Key.Key_X, CTRL)
    assert s.doc.item_count() == 3


def test_nudge_with_arrow_keys(s):
    s.tools.tool = "rect"
    drag(s, [(100, 100), (200, 200)])
    s.tools.tool = "select"
    drag(s, [(100, 150), (100, 150)])
    key(s, Qt.Key.Key_Right)
    key(s, Qt.Key.Key_Down, SHIFT)
    assert s.doc.all_items()[0].p1 == QPointF(101, 110)


def test_style_change_applies_to_selection(s):
    s.tools.tool = "rect"
    s.tools.color = "#ff0000"
    drag(s, [(100, 100), (200, 200)])
    s.tools.tool = "select"
    drag(s, [(100, 150), (100, 150)])
    s.tools.color = "#00ff00"
    s.tools.width = 9
    it = s.doc.all_items()[0]
    assert it.color == "#00ff00" and it.width == 9
    s.doc.undo()
    s.doc.undo()
    assert it.color == "#ff0000"


def test_arrange_keys(s):
    s.tools.tool = "rect"
    drag(s, [(100, 100), (300, 300)])
    drag(s, [(120, 120), (320, 320)])
    a, b = s.doc.all_items()
    s.tools.tool = "select"
    drag(s, [(101, 200), (101, 200)])
    assert s.selection == [a]
    key(s, Qt.Key.Key_BracketRight, CTRL | SHIFT)
    assert s.doc.layers[0].items == [b, a]


def test_select_all(s):
    s.tools.tool = "rect"
    drag(s, [(100, 100), (200, 200)])
    drag(s, [(300, 100), (400, 200)])
    key(s, Qt.Key.Key_A, CTRL)
    assert len(s.selection) == 2 and s.tools.tool == "select"
    key(s, Qt.Key.Key_Escape)
    assert s.selection == []


def test_text_tool_creates_and_edits_text(s):
    s.tools.tool = "text"
    s.tools.width = 40
    QTest.mouseClick(s, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, P(120, 140))
    assert s.is_editing_text()
    s._text_edit.setPlainText("Hello\nCreativeBoard")
    s.commit_text()
    t = s.doc.all_items()[0]
    assert isinstance(t, Text) and t.text == "Hello\nCreativeBoard" and t.size == 40
    assert t.pos == QPointF(120, 140)
    # clicking on the text re-opens it; clearing it deletes it
    QTest.mouseClick(s, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, P(125, 150))
    assert s.is_editing_text()
    s._text_edit.setPlainText("Changed")
    s.commit_text()
    assert s.doc.all_items()[0].text == "Changed" and s.doc.item_count() == 1
    s.doc.undo()
    assert s.doc.all_items()[0].text == "Hello\nCreativeBoard"
    QTest.mouseClick(s, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, P(125, 150))
    s._text_edit.setPlainText("   ")
    s.commit_text()
    assert s.doc.item_count() == 0


def test_empty_text_not_created(s):
    s.tools.tool = "text"
    QTest.mouseClick(s, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, P(50, 50))
    s.commit_text()
    assert s.doc.item_count() == 0


def test_text_escape_commits(s):
    s.tools.tool = "text"
    QTest.mouseClick(s, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, P(50, 50))
    s._text_edit.setPlainText("abc")
    QTest.keyClick(s._text_edit, Qt.Key.Key_Escape)
    assert s.doc.item_count() == 1 and not s.is_editing_text()


def test_laser_does_not_modify_document(s):
    s.tools.tool = "laser"
    drag(s, line_pts(100, 100, 300, 300))
    assert s.doc.item_count() == 0 and not s.doc.modified
    assert len(s.laser.points) > 3
    QTest.qWait(900)
    s.laser.prune()
    assert not s.laser


def test_rapid_tool_switch_mid_stroke_is_safe(s):
    s.tools.tool = "pen"
    drag(s, line_pts(10, 10, 100, 100), release=False)
    s.tools.tool = "rect"
    QTest.mouseRelease(s, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, P(100, 100))
    assert s.doc.item_count() == 0 and s.preview is None
