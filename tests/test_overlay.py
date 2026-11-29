import os

import pytest
from PySide6.QtCore import QPointF, QRect, Qt
from PySide6.QtGui import QColor, QGuiApplication, QImage
from PySide6.QtTest import QTest

from creativeboard.core.items import Shape, Stroke
from creativeboard.state import AppSettings, ToolSettings
from creativeboard.ui.overlay import OverlayController
from tests.helpers import drag, line_pts, key


@pytest.fixture
def ov(tmp_path):
    tools = ToolSettings()
    c = OverlayController(tools, AppSettings(str(tmp_path / "s.ini")))
    c.capture_delay_ms = 5
    c.start()
    QTest.qWait(5)
    yield c
    c.shutdown()


def fake_grabber(color="#204080"):
    def grab(screen):
        g = screen.geometry()
        img = QImage(g.width(), g.height(), QImage.Format.Format_ARGB32_Premultiplied)
        img.fill(QColor(color))
        return img
    return grab


def test_window_flags_and_coverage(ov):
    f = ov.window.windowFlags()
    assert f & Qt.WindowType.WindowStaysOnTopHint and f & Qt.WindowType.FramelessWindowHint
    assert f & Qt.WindowType.Tool
    assert ov.window.testAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
    assert ov.window.geometry() == QGuiApplication.primaryScreen().geometry()


def test_starts_in_interaction_mode_click_through(ov):
    assert ov.interact and ov.window.click_through and not ov.window.capture_input
    assert ov.window.isVisible()


def test_toggle_between_interaction_and_drawing(ov):
    seen = []
    ov.interactChanged.connect(seen.append)
    ov.set_interact(False)
    assert not ov.interact and not ov.window.click_through and ov.window.capture_input
    ov.toggle_mode()
    assert ov.interact and ov.window.click_through
    assert seen == [False, True]


def test_draw_in_drawing_mode_all_tools(ov):
    ov.set_interact(False)
    w = ov.window
    for tool in ("pen", "highlighter", "line", "arrow", "rect", "ellipse"):
        ov.tools.tool = tool
        drag(w, line_pts(100, 100, 300, 250, 8))
    assert ov.doc.item_count() == 6
    ov.undo()
    assert ov.doc.item_count() == 5
    ov.redo()
    assert ov.doc.item_count() == 6
    ov.clear()
    assert ov.doc.item_count() == 0
    ov.undo()
    assert ov.doc.item_count() == 6


def test_escape_returns_to_interaction_mode(ov):
    ov.set_interact(False)
    ov.window.setFocus()
    key(ov.window, Qt.Key.Key_Escape)
    assert ov.interact


def test_right_button_is_temporary_eraser(ov):
    ov.set_interact(False)
    ov.tools.tool = "pen"
    drag(ov.window, line_pts(100, 200, 400, 200, 30))
    ov.tools.width = 20
    ov.tools.tool = "pen"
    ov.tools.tool = "eraser"
    ov.tools.width = 40
    ov.tools.tool = "pen"
    drag(ov.window, [(250, 190), (250, 210)], button=Qt.MouseButton.RightButton)
    assert ov.doc.item_count() == 2          # stroke split by the quick eraser
    assert ov.tools.tool == "pen"            # tool unchanged


def test_hide_annotations_forces_interaction_and_hides_window(ov):
    ov.set_interact(False)
    ov.set_annotations_visible(False)
    assert ov.interact and not ov.window.isVisible()
    ov.set_annotations_visible(True)
    assert ov.window.isVisible() and ov.annotations_visible
    ov.set_annotations_visible(False)
    ov.set_interact(False)                    # drawing again re-shows them
    assert ov.annotations_visible and ov.window.isVisible()


def test_whiteboard_backgrounds(ov):
    ov.set_background("white")
    assert ov.window.overlay_background == QColor("#FFFFFF")
    ov.set_background("none")
    assert ov.window.overlay_background is None
    with pytest.raises(ValueError):
        ov.set_background("pink")


def test_save_load_annotations_roundtrip(ov, tmp_path):
    ov.doc.add_item(Shape("rect", QPointF(10, 10), QPointF(100, 80), color="#ff0000"))
    ov.doc.add_item(Stroke([QPointF(1, 1), QPointF(50, 50)], width=5))
    path = str(tmp_path / "ann.cbp")
    ov.save_project(path)
    ov.clear()
    assert ov.doc.item_count() == 0
    ov.load_project(path)
    assert ov.doc.item_count() == 2
    assert ov.doc.page_width == QGuiApplication.primaryScreen().geometry().width()
    assert ov.doc.background is None


def test_export_png_is_transparent_with_content(ov, tmp_path):
    ov.doc.add_item(Shape("rect", QPointF(10, 10), QPointF(100, 80), fill="#00ff00", width=2))
    p = str(tmp_path / "a.png")
    ov.export_png(p)
    img = QImage(p)
    assert img.hasAlphaChannel()
    assert QColor.fromRgba(img.pixel(50, 40)).alpha() == 255
    assert QColor.fromRgba(img.pixel(500, 500)).alpha() == 0


def test_screenshot_composites_annotations_over_desktop(ov, tmp_path):
    ov.grabber = fake_grabber("#204080")
    ov.doc.add_item(Shape("rect", QPointF(20, 20), QPointF(120, 100), fill="#ff0000", color="#ff0000", width=2))
    img = ov.compose_screenshot()
    assert QColor(img.pixel(60, 60)).name() == "#ff0000"       # annotation on top
    assert QColor(img.pixel(400, 400)).name() == "#204080"     # desktop elsewhere


def test_screenshot_region_crops(ov):
    ov.grabber = fake_grabber()
    img = ov.compose_screenshot(QRect(10, 20, 200, 100))
    assert (img.width(), img.height()) == (200, 100)


def test_screenshot_hidden_annotations_not_included(ov):
    ov.grabber = fake_grabber("#204080")
    ov.doc.add_item(Shape("rect", QPointF(20, 20), QPointF(120, 100), fill="#ff0000", width=2))
    ov.annotations_visible = False
    assert QColor(ov.compose_screenshot().pixel(60, 60)).name() == "#204080"


def test_screenshot_saves_file_and_clipboard_and_restores_window(ov, tmp_path):
    ov.grabber = fake_grabber()
    saved = []
    ov.screenshotSaved.connect(saved.append)
    ov.screenshot(directory=str(tmp_path))
    assert not ov.window.isVisible()                       # hidden while grabbing
    QTest.qWait(80)
    assert len(saved) == 1 and os.path.exists(saved[0])
    assert saved[0].startswith(str(tmp_path)) and QImage(saved[0]).width() > 0
    assert ov.window.isVisible()
    assert not QGuiApplication.clipboard().image().isNull()
    ov.screenshot(directory=str(tmp_path))
    QTest.qWait(80)
    assert len(os.listdir(tmp_path)) == 2                  # unique names, nothing overwritten


def test_screenshot_ignores_reentrancy(ov, tmp_path):
    ov.grabber = fake_grabber()
    ov.screenshot(directory=str(tmp_path))
    ov.screenshot(directory=str(tmp_path))
    QTest.qWait(80)
    assert len(os.listdir(tmp_path)) == 1


def test_region_selection_flow(ov):
    results = []
    ov.window.begin_region(results.append)
    assert ov.window.selecting_region
    drag(ov.window, [(100, 100), (200, 180), (300, 260)])
    assert results == [QRect(100, 100, 200, 160)] and not ov.window.selecting_region
    ov.window.begin_region(results.append)
    key(ov.window, Qt.Key.Key_Escape)
    assert results[-1] is None


def test_region_capture_callback_gets_pixmap_without_saving(ov, tmp_path):
    ov.grabber = fake_grabber("#112233")
    calls, captured = [], []
    ov.regionCaptured.connect(captured.append)
    ov.begin_region_screenshot(callback=calls.append)
    drag(ov.window, [(10, 10), (110, 80)])
    assert len(calls) == 1 and len(captured) == 1
    assert captured[0].toImage() == calls[0].toImage()
    assert (calls[0].width(), calls[0].height()) == (100, 70)
    assert QColor(calls[0].toImage().pixel(5, 5)).name() == "#112233"
    assert not list(tmp_path.glob("*.png"))


def test_region_capture_cancel_skips_callback(ov):
    msgs, calls = [], []
    ov.notify.connect(msgs.append)
    ov.begin_region_screenshot(callback=calls.append)
    key(ov.window, Qt.Key.Key_Escape)
    assert calls == [] and msgs[-1] == "Screenshot cancelled"


def test_laser_in_overlay_leaves_no_annotations(ov):
    ov.set_interact(False)
    ov.tools.tool = "laser"
    drag(ov.window, line_pts(100, 100, 400, 300))
    assert ov.doc.item_count() == 0 and ov.window.laser


def test_autosave_and_restore(ov, tmp_path, monkeypatch):
    monkeypatch.setattr("creativeboard.state.config_dir", lambda: str(tmp_path))
    ov.doc.add_item(Stroke([QPointF(1, 1), QPointF(9, 9)]))
    ov.autosave()
    ov.clear()
    assert ov.restore_last_session() and ov.doc.item_count() == 1
