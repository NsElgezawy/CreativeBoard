import pytest
from PySide6.QtCore import QPointF, QRectF

from creativeboard.core.document import Document
from creativeboard.core.items import Shape, Stroke, Text


def P(x, y):
    return QPointF(x, y)


def stroke(x=0):
    return Stroke([P(x, 0), P(x + 10, 10)], width=4)


def test_add_undo_redo():
    d = Document()
    s = stroke()
    d.add_item(s)
    assert d.item_count() == 1 and d.modified
    assert d.undo() and d.item_count() == 0 and not d.modified
    assert d.redo() and d.all_items() == [s]
    assert not d.redo()


def test_new_action_clears_redo():
    d = Document()
    d.add_item(stroke())
    d.undo()
    d.add_item(stroke(5))
    assert not d.undo_stack.can_redo


def test_modified_tracking_and_mark_saved():
    d = Document()
    seen = []
    d.modified_changed.connect(seen.append)
    d.add_item(stroke())
    d.mark_saved()
    assert not d.modified
    d.add_item(stroke(3))
    assert d.modified
    d.undo()
    assert not d.modified
    d.undo()
    assert d.modified  # now differs from the saved state
    assert seen == [True, False, True, False, True]


def test_macro_is_single_undo_step():
    d = Document()
    with d.macro("batch"):
        d.add_item(stroke())
        d.add_item(stroke(20))
    assert d.item_count() == 2 and len(d.undo_stack) == 1
    d.undo()
    assert d.item_count() == 0


def test_delete_and_undo():
    d = Document()
    a, b = stroke(), stroke(30)
    d.add_items([a, b])
    d.delete_items([a])
    assert d.all_items() == [b]
    d.undo()
    assert d.all_items() == [a, b]


def test_change_items_undo_redo_and_noop():
    d = Document()
    s = Shape("rect", P(0, 0), P(10, 10))
    d.add_item(s)
    assert d.change_items([s], lambda i: i.translate(5, 0), "Move")
    assert s.p1 == P(5, 0)
    d.undo()
    assert s.p1 == P(0, 0)
    d.redo()
    assert s.p1 == P(5, 0)
    assert not d.change_items([s], lambda i: None)  # no-op records nothing


def test_commit_change_after_live_edit():
    d = Document()
    s = Shape("rect", P(0, 0), P(10, 10))
    d.add_item(s)
    before = [s.state()]
    s.translate(40, 40)  # live manipulation
    assert d.commit_change([s], before, "Move")
    d.undo()
    assert s.p1 == P(0, 0)


def test_layers_add_remove_reorder():
    d = Document()
    l2 = d.add_layer()
    l3 = d.add_layer("Top")
    assert [l.name for l in d.layers][-1] == "Top" and d.active_layer is l3
    assert d.move_layer(l3, -1)
    assert d.layers[1] is l3 and d.layers[2] is l2
    assert d.remove_layer(l3)
    assert l3 not in d.layers
    d.undo()
    assert l3 in d.layers
    d.undo()  # move
    d.undo()  # add l3
    d.undo()  # add l2
    assert len(d.layers) == 1


def test_cannot_remove_last_layer_clears_instead():
    d = Document()
    d.add_item(stroke())
    assert not d.remove_layer(d.layers[0])
    assert len(d.layers) == 1 and d.item_count() == 0


def test_layer_props_and_opacity_merge():
    d = Document()
    layer = d.layers[0]
    d.set_layer_props(layer, visible=False)
    assert not layer.visible
    d.undo()
    assert layer.visible
    for v in (0.9, 0.8, 0.7, 0.5):
        d.set_layer_props(layer, opacity=v)
    assert layer.opacity == 0.5
    d.undo()
    assert layer.opacity == 1.0  # all merged into one step


def test_duplicate_and_merge_down():
    d = Document()
    d.add_item(stroke())
    top = d.add_layer()
    d.add_item(stroke(50), top)
    dup = d.duplicate_layer(top)
    assert dup.items[0] is not top.items[0]
    assert d.merge_down(top)
    assert top not in d.layers
    assert len(d.layers[0].items) == 2
    d.undo()
    assert top in d.layers and len(d.layers[0].items) == 1


def test_hit_test_respects_visibility_lock_and_order():
    d = Document()
    a = Shape("rect", P(0, 0), P(50, 50), fill="#ff0000")
    d.add_item(a)
    top = d.add_layer()
    b = Shape("rect", P(10, 10), P(60, 60), fill="#00ff00")
    d.add_item(b, top)
    assert d.hit_test(P(20, 20)) is b
    d.set_layer_props(top, locked=True)
    assert d.hit_test(P(20, 20)) is a
    d.set_layer_props(top, locked=False, visible=False)
    assert d.hit_test(P(20, 20)) is a
    assert d.hit_test(P(500, 500)) is None


def test_items_in_rect():
    d = Document()
    a = Shape("rect", P(0, 0), P(10, 10))
    b = Shape("rect", P(100, 100), P(110, 110))
    d.add_items([a, b])
    assert d.items_in_rect(QRectF(-5, -5, 30, 30)) == [a]
    assert set(map(id, d.items_in_rect(QRectF(-5, -5, 500, 500)))) == {id(a), id(b)}


def test_reorder_items():
    d = Document()
    a, b, c = (Shape("rect", P(i, i), P(i + 5, i + 5)) for i in range(3))
    d.add_items([a, b, c])
    d.reorder_items([a], "front")
    assert d.layers[0].items == [b, c, a]
    d.reorder_items([a], "backward")
    assert d.layers[0].items == [b, a, c]
    d.reorder_items([c], "back")
    assert d.layers[0].items == [c, b, a]
    d.undo()
    d.undo()
    d.undo()
    assert d.layers[0].items == [a, b, c]


def test_move_items_to_layer():
    d = Document()
    a = stroke()
    d.add_item(a)
    l2 = d.add_layer()
    d.move_items_to_layer([a], l2)
    assert a in l2.items and a not in d.layers[0].items
    d.undo()
    assert a in d.layers[0].items and a not in l2.items


def test_set_page_undo():
    d = Document(800, 600)
    d.set_page(1024, 768, "#000000")
    assert (d.page_width, d.page_height, d.background) == (1024, 768, "#000000")
    d.undo()
    assert (d.page_width, d.page_height, d.background) == (800, 600, "#ffffff")


def test_clear_all_single_undo():
    d = Document()
    d.add_item(stroke())
    l2 = d.add_layer()
    d.add_item(stroke(9), l2)
    d.clear_all()
    assert d.item_count() == 0
    d.undo()
    assert d.item_count() == 2


def test_undo_limit():
    d = Document()
    d.undo_stack.limit = 5
    for i in range(20):
        d.add_item(stroke(i))
    assert len(d.undo_stack) == 5
    for _ in range(10):
        d.undo()
    assert d.item_count() == 15


def test_from_dict_rejects_garbage():
    with pytest.raises(ValueError):
        Document.from_dict({"format": "other"})
    with pytest.raises(ValueError):
        Document.from_dict({"format": "creativeboard", "version": 99})
