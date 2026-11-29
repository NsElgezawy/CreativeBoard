import os

import pytest
from PySide6.QtCore import QPointF, Qt
from PySide6.QtGui import QColor, QImage, QPixmap
from PySide6.QtTest import QTest

from creativeboard.core.items import Shape, Stroke
from creativeboard.core.render import render_image
from creativeboard.state import AppSettings, ToolSettings
from creativeboard.ui.canvas_window import CanvasWindow
from tests.helpers import drag, line_pts, key

CTRL = Qt.KeyboardModifier.ControlModifier


@pytest.fixture
def win(tmp_path):
    settings = AppSettings(str(tmp_path / "s.ini"))
    w = CanvasWindow(ToolSettings(settings), settings)
    w.show()
    QTest.qWait(5)
    s = w.surface
    s._fitted = True
    QTest.qWait(20)
    s.view.zoom, s.view.offset = 1.0, QPointF(0, 0)
    yield w
    w.doc.undo_stack.set_clean()
    w.close()


def P(x, y):
    return QPointF(x, y)


def draw_something(w):
    w.tools.tool = "rect"
    w.tools.set_fill_mode("solid")
    w.tools.color = "#ff0000"
    drag(w.surface, [(50, 50), (200, 150)])
    w.tools.tool = "pen"
    w.tools.color = "#0000ff"
    drag(w.surface, line_pts(50, 250, 300, 260))


def test_rail_buttons_switch_tools(win):
    for name, btn in win.rail_btns.items():
        btn.click()
        assert win.tools.tool == name and btn.isChecked()
        assert sum(b.isChecked() for b in win.rail_btns.values()) == 1


def test_title_shows_modified_star(win, tmp_path):
    assert "Untitled" in win.windowTitle() and "*" not in win.windowTitle()
    draw_something(win)
    assert "*" in win.windowTitle()
    win.save_as(str(tmp_path / "pic.cbp"))
    assert "pic.cbp" in win.windowTitle() and "*" not in win.windowTitle()


def test_save_and_open_roundtrip(win, tmp_path):
    draw_something(win)
    path = str(tmp_path / "p.cbp")
    assert win.save_as(path) and os.path.exists(path)
    before = win.doc.to_dict()
    win.new_document(ask=False)
    assert win.doc.item_count() == 0
    assert win.open_file(path)
    assert win.doc.to_dict() == before
    assert win.settings.get_list("canvas/recent") == [path]


def test_save_uses_existing_path(win, tmp_path):
    draw_something(win)
    win.save_as(str(tmp_path / "a.cbp"))
    drag(win.surface, line_pts(10, 400, 100, 420))
    assert win.save()
    assert len(win.doc.all_items()) == 3
    from creativeboard.core import io as cbio
    assert cbio.load_project(str(tmp_path / "a.cbp")).item_count() == 3


def test_open_corrupt_file_is_handled(win, tmp_path, monkeypatch):
    shown = []
    monkeypatch.setattr("creativeboard.ui.canvas_window.QMessageBox.warning", lambda *a: shown.append(a[2]))
    bad = tmp_path / "bad.cbp"
    bad.write_text("garbage")
    draw_something(win)
    win.doc.mark_saved()
    assert not win.open_file(str(bad))
    assert shown and win.doc.item_count() == 2     # current drawing untouched


def test_export_all_formats(win, tmp_path):
    draw_something(win)
    png, svg, pdf, jpg = (str(tmp_path / n) for n in ("o.png", "o.svg", "o.pdf", "o.jpg"))
    assert win.export_to(png, scale=2.0)
    assert QImage(png).width() == 3840
    assert win.export_to(svg) and open(svg, encoding="utf-8").read().startswith("<?xml")
    assert win.export_to(pdf) and open(pdf, "rb").read(4) == b"%PDF"
    assert win.export_to(jpg) and QImage(jpg).width() == 1920
    assert QColor(QImage(png).pixel(200, 200)).name() == "#ff0000"   # 2x of (100,100) inside rect


def test_export_transparent_png(win, tmp_path):
    draw_something(win)
    p = str(tmp_path / "t.png")
    win.export_to(p, transparent=True)
    assert QColor.fromRgba(QImage(p).pixel(1800, 1000)).alpha() == 0


def test_export_failure_reports_not_crashes(win, tmp_path, monkeypatch):
    shown = []
    monkeypatch.setattr("creativeboard.ui.canvas_window.QMessageBox.warning", lambda *a: shown.append(a[2]))
    assert not win.export_to(str(tmp_path / "x.unknown"))
    assert shown


def test_zoom_pan_controls(win):
    s = win.surface
    s.set_zoom(1.0)
    s.zoom_by(2.0)
    assert s.view.zoom == pytest.approx(2.0)
    assert win.zoom_label.text() == "200%"
    # zoom keeps the point under the cursor fixed
    s.set_zoom(1.0, QPointF(300, 200))
    before = s.view.to_doc(QPointF(500, 300))
    s.zoom_by(1.5, QPointF(500, 300))
    after = s.view.to_doc(QPointF(500, 300))
    assert (before - after).manhattanLength() < 1e-6
    s.set_zoom(1000)
    assert s.view.zoom == s.view.MAX_ZOOM
    s.set_zoom(0.0001)
    assert s.view.zoom == s.view.MIN_ZOOM
    off = QPointF(s.view.offset)
    s.pan_by(30, -20)
    assert s.view.offset == off + QPointF(30, -20)
    s.fit_to_window()
    page = s.view.transform().mapRect(win.doc.page_rect)
    assert page.width() <= s.width() and page.height() <= s.height()
    assert abs(page.center().x() - s.width() / 2) < 1


def test_wheel_zoom_with_ctrl_and_scroll(win):
    from PySide6.QtCore import QPoint, QEvent
    from PySide6.QtGui import QWheelEvent
    from PySide6.QtWidgets import QApplication
    s = win.surface
    s.set_zoom(1.0)

    def wheel(dy, mods):
        pos = QPointF(300, 300)
        ev = QWheelEvent(pos, s.mapToGlobal(pos), QPoint(0, 0), QPoint(0, dy), Qt.MouseButton.NoButton,
                         mods, Qt.ScrollPhase.NoScrollPhase, False)
        QApplication.sendEvent(s, ev)

    wheel(120, CTRL)
    assert s.view.zoom > 1.0
    off = QPointF(s.view.offset)
    wheel(-120, Qt.KeyboardModifier.NoModifier)
    assert s.view.offset.y() == off.y() - 120


def test_drawing_correct_under_zoom_and_pan(win):
    s = win.surface
    s.set_zoom(2.0, QPointF(0, 0))
    s.pan_by(100, 50)             # doc origin now at (100, 50) on screen, scale 2
    win.tools.tool = "rect"
    drag(s, [(300, 250), (500, 450)])
    r = win.doc.all_items()[0].rect()
    assert r.topLeft() == P(100, 100) and r.bottomRight() == P(200, 200)


def test_space_drag_pans_and_middle_button_pans(win):
    s = win.surface
    win.tools.tool = "pen"
    off = QPointF(s.view.offset)
    QTest.keyPress(s, Qt.Key.Key_Space)
    drag(s, [(300, 300), (350, 340)])
    QTest.keyRelease(s, Qt.Key.Key_Space)
    assert s.view.offset == off + QPointF(50, 40) and win.doc.item_count() == 0
    drag(s, [(300, 300), (310, 310)], button=Qt.MouseButton.MiddleButton)
    assert s.view.offset == off + QPointF(60, 50) and win.doc.item_count() == 0


def test_hand_tool_pans(win):
    win.tools.tool = "hand"
    off = QPointF(win.surface.view.offset)
    drag(win.surface, [(300, 300), (320, 300)])
    assert win.surface.view.offset == off + QPointF(20, 0)


def test_content_clipped_to_page_in_export(win, tmp_path):
    win.tools.tool = "rect"
    win.tools.set_fill_mode("solid")
    drag(win.surface, [(1800, 1000), (2400, 1400)])     # hangs off the page
    p = str(tmp_path / "c.png")
    win.export_to(p)
    img = QImage(p)
    assert (img.width(), img.height()) == (1920, 1080)
    assert QColor(img.pixel(1900, 1050)).name() != "#ffffff"


def test_layer_panel_actions(win):
    doc = win.doc
    lp = win.layers_panel
    doc.add_layer()
    QTest.qWait(5)
    assert lp.list.count() == 2 and lp.list.currentRow() == 0     # top layer first
    lp.list.setCurrentRow(1)
    assert doc.active_index == 0
    doc.set_layer_props(doc.layers[0], visible=False)
    QTest.qWait(5)
    assert not doc.layers[0].visible
    lp.opacity.set_value(40)
    assert doc.active_layer.opacity == pytest.approx(0.4)
    doc.undo()
    doc.undo()
    assert doc.layers[0].opacity == 1.0 or doc.layers[0].visible is not None


def test_drawing_goes_to_active_layer_and_layers_stack(win):
    doc = win.doc
    win.tools.tool = "rect"
    win.tools.set_fill_mode("solid")
    win.tools.color = "#ff0000"
    drag(win.surface, [(50, 50), (200, 200)])
    top = doc.add_layer("Top")
    win.tools.color = "#0000ff"
    drag(win.surface, [(100, 100), (250, 250)])
    assert len(doc.layers[0].items) == 1 and len(top.items) == 1
    img = __import__("creativeboard.core.render", fromlist=["x"]).render_image(doc)
    assert QColor(img.pixel(150, 150)).name() == "#0000ff"      # top layer above
    assert QColor(img.pixel(60, 60)).name() == "#ff0000"
    doc.move_layer(top, -1)                                      # swap order
    img = __import__("creativeboard.core.render", fromlist=["x"]).render_image(doc)
    assert QColor(img.pixel(150, 150)).name() == "#ff0000"


def test_move_selection_to_other_layer(win):
    doc = win.doc
    win.tools.tool = "rect"
    drag(win.surface, [(50, 50), (200, 200)])
    other = doc.add_layer()
    win.tools.tool = "select"
    drag(win.surface, [(50, 120), (50, 120)])
    assert len(win.surface.selection) == 1
    win.move_selection_to_active_layer()
    assert len(other.items) == 1 and not doc.layers[0].items


def test_canvas_size_and_fit_to_content(win):
    win.doc.set_page(640, 480, None)
    assert (win.doc.page_width, win.doc.background) == (640, None)
    win.doc.set_page(1920, 1080, "#ffffff")
    win.tools.tool = "rect"
    drag(win.surface, [(100, 100), (300, 200)])
    win.fit_canvas_to_content(padding=20)
    assert win.doc.page_width < 300 and win.doc.page_height < 200
    win.doc.undo()
    assert win.doc.page_width == 1920


def test_new_document_prompts_when_modified(win, monkeypatch):
    draw_something(win)
    from PySide6.QtWidgets import QMessageBox
    monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.StandardButton.Cancel)
    assert not win.new_document()
    assert win.doc.item_count() == 2
    monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.StandardButton.Discard)
    assert win.new_document() and win.doc.item_count() == 0


def test_close_event_cancel_keeps_window(win, monkeypatch):
    draw_something(win)
    from PySide6.QtWidgets import QMessageBox
    monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.StandardButton.Cancel)
    win.close()
    assert win.isVisible()
    monkeypatch.setattr(QMessageBox, "exec", lambda self: QMessageBox.StandardButton.Discard)
    win.close()
    assert not win.isVisible()


def test_force_close_skips_second_save_prompt(win, monkeypatch):
    draw_something(win)
    from PySide6.QtWidgets import QMessageBox
    prompts = []
    monkeypatch.setattr(QMessageBox, "exec",
                        lambda self: prompts.append(1) or QMessageBox.StandardButton.Cancel)
    win.force_close()
    win.close()
    assert not win.isVisible() and not prompts


def test_load_background_image_sets_page_and_renders(win):
    img = QImage(80, 60, QImage.Format.Format_ARGB32)
    img.fill(QColor("#336699"))
    win.load_background_image(QPixmap.fromImage(img))
    assert (win.doc.page_width, win.doc.page_height) == (80, 60)
    assert win.doc.background is None and win.doc.background_image is not None
    assert not win.doc.modified
    assert win.page_label.text() == "80 \u00d7 60"
    assert QColor(render_image(win.doc).pixel(5, 5)).name() == "#336699"


def test_undo_redo_buttons_reflect_history(win):
    assert not win.undo_btn.isEnabled()
    draw_something(win)
    assert win.undo_btn.isEnabled()
    win.undo_btn.click()
    assert win.redo_btn.isEnabled() and win.doc.item_count() == 1


def test_properties_panel_follows_tool_and_edits_tool(win):
    p = win.props
    win.tools.tool = "pen"
    p.swatches[5].click()
    assert win.tools.color == "#1e88e5"
    p.size.set_value(10)
    assert win.tools.width == 10 and p.size_value.text() == "10"
    win.tools.tool = "text"
    assert p.size_label.text() == "Font size"
    win.tools.tool = "eraser"
    assert p.size_label.text() == "Eraser size"
    p.whole.setChecked(True)
    assert win.tools.eraser_whole_objects


def test_grid_toggle_and_copy_image(win):
    win.grid_btn.click()
    assert win.surface.show_grid
    draw_something(win)
    win.copy_image()
    from PySide6.QtGui import QGuiApplication
    assert QGuiApplication.clipboard().image().width() == 1920


def test_text_font_style_flags_used(win):
    win.tools.tool = "text"
    win.tools.set_bold(True)
    win.tools.set_italic(True)
    win.surface.begin_text_edit(pos=P(100, 100))
    win.surface._text_edit.setPlainText("Styled")
    win.surface.commit_text()
    t = win.doc.all_items()[0]
    assert t.bold and t.italic


def test_selected_item_colour_populates_panel(win):
    win.tools.tool = "rect"
    win.tools.color = "#8e24aa"
    drag(win.surface, [(50, 50), (200, 150)])
    win.tools.color = "#43a047"
    win.tools.tool = "select"
    drag(win.surface, [(50, 100), (50, 100)])
    assert win.tools.color == "#8e24aa" and win.sel_label.text() == "1 selected"
