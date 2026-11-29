import pytest
from PySide6.QtCore import QPoint, Qt
from PySide6.QtTest import QTest

from creativeboard.state import AppSettings, ToolSettings
from creativeboard.ui.toolbar import COLLAPSED, EXPANDED, MINI, FloatingToolbar


@pytest.fixture
def env(tmp_path):
    settings = AppSettings(str(tmp_path / "s.ini"))
    tools = ToolSettings(settings)
    tb = FloatingToolbar(tools, settings)
    tb.show()
    yield tb, tools, settings
    tb.close()


def test_window_flags_always_on_top_no_focus(env):
    tb, *_ = env
    f = tb.windowFlags()
    assert f & Qt.WindowType.WindowStaysOnTopHint
    assert f & Qt.WindowType.FramelessWindowHint
    assert f & Qt.WindowType.WindowDoesNotAcceptFocus
    assert f & Qt.WindowType.Tool                     # no taskbar entry
    assert tb.testAttribute(Qt.WidgetAttribute.WA_ShowWithoutActivating)


def test_three_modes_have_decreasing_size(env):
    tb, *_ = env
    sizes = {}
    for m in (EXPANDED, MINI, COLLAPSED):
        tb.set_mode(m)
        sizes[m] = tb.width() * tb.height()
    assert sizes[EXPANDED] > sizes[MINI] > sizes[COLLAPSED]
    tb.set_mode(MINI)
    assert tb.width() < 330 and tb.height() < 60      # "extremely small"
    tb.set_mode(COLLAPSED)
    assert tb.width() <= 48


def test_mode_changes_visible_widgets(env):
    tb, *_ = env
    tb.set_mode(COLLAPSED)
    assert tb.orb.isVisibleTo(tb) and not tb.tool_btns["pen"].isVisibleTo(tb)
    tb.set_mode(MINI)
    assert tb.tool_btns["pen"].isVisibleTo(tb) and not tb.tool_btns["rect"].isVisibleTo(tb)
    tb.set_mode(EXPANDED)
    assert all(b.isVisibleTo(tb) for b in tb.tool_btns.values()) and tb.slider.isVisibleTo(tb)


def test_cycle_mode(env):
    tb, *_ = env
    tb.set_mode(MINI)
    tb.cycle_mode()
    assert tb.mode == EXPANDED
    tb.cycle_mode()
    assert tb.mode == COLLAPSED
    tb.cycle_mode()
    assert tb.mode == MINI


def test_mode_persists(env, tmp_path):
    tb, tools, settings = env
    tb.set_mode(COLLAPSED)
    settings.sync()
    tb2 = FloatingToolbar(tools, AppSettings(settings.path))
    assert tb2.mode == COLLAPSED
    tb2.close()


def test_click_tool_button_selects_tool_and_requests_drawing(env):
    tb, tools, _ = env
    tb.set_mode(EXPANDED)
    got = []
    tb.interactToggled.connect(got.append)
    tb.set_interact_mode(True)
    tb.tool_btns["arrow"].click()
    assert tools.tool == "arrow" and got == [False]
    assert tb.tool_btns["arrow"].isChecked() is False   # not drawing yet (controller flips it)
    tb.set_interact_mode(False)
    assert tb.tool_btns["arrow"].isChecked()


def test_tool_change_from_keyboard_updates_buttons(env):
    tb, tools, _ = env
    tb.set_mode(EXPANDED)
    tb.set_interact_mode(False)
    tools.tool = "ellipse"
    assert tb.tool_btns["ellipse"].isChecked() and not tb.tool_btns["pen"].isChecked()


def test_slider_and_color_sync_with_tools(env):
    tb, tools, _ = env
    tb.set_mode(EXPANDED)
    tools.tool = "pen"
    tb.slider.set_value(12)
    assert tools.width == 12
    tools.color = "#00ff00"
    assert tb.color_btn._color.name() == "#00ff00"
    tools.tool = "eraser"
    assert tb.slider.value() == pytest.approx(tools.width, abs=1.0)


def test_fill_button_only_for_closed_shapes(env):
    tb, tools, _ = env
    tb.set_mode(EXPANDED)
    tools.tool = "pen"
    assert not tb.fill_btn.isEnabled()
    tools.tool = "rect"
    assert tb.fill_btn.isEnabled()
    tb.fill_btn.click()
    assert tools.fill_mode == "tint" and tb.fill_btn.icon_name() == "rect_fill"


def test_action_buttons_emit_signals(env):
    tb, *_ = env
    tb.set_mode(EXPANDED)
    seen = []
    for sig, name in ((tb.undoRequested, "undo"), (tb.redoRequested, "redo"), (tb.clearRequested, "clear"),
                      (tb.screenshotRequested, "shot"), (tb.regionRequested, "region"),
                      (tb.regionToCanvasRequested, "region_canvas"), (tb.saveRequested, "save"),
                      (tb.canvasRequested, "canvas"), (tb.quitRequested, "quit")):
        sig.connect(lambda n=name: seen.append(n))
    tb.set_history_state(True, True)
    for b in (tb.undo_btn, tb.redo_btn, tb.clear_btn, tb.shot_btn, tb.region_btn,
              tb.region_canvas_btn, tb.save_btn, tb.canvas_btn, tb.quit_btn):
        b.click()
    assert seen == ["undo", "redo", "clear", "shot", "region", "region_canvas", "save",
                    "canvas", "quit"]


def test_history_buttons_enable_state(env):
    tb, *_ = env
    tb.set_history_state(False, False)
    assert not tb.undo_btn.isEnabled() and not tb.redo_btn.isEnabled()
    tb.set_history_state(True, False)
    assert tb.undo_btn.isEnabled() and not tb.redo_btn.isEnabled()


def test_interact_button_toggles(env):
    tb, *_ = env
    got = []
    tb.interactToggled.connect(got.append)
    tb.set_interact_mode(True)
    tb.interact_btn.click()
    tb.set_interact_mode(False)
    tb.interact_btn.click()
    assert got == [False, True]


def test_drag_moves_and_remembers_position(env):
    tb, tools, settings = env
    tb.set_mode(MINI)
    start = tb.pos()
    QTest.mousePress(tb, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(5, 5))
    from PySide6.QtCore import QEvent, QPointF
    from PySide6.QtGui import QMouseEvent
    from PySide6.QtWidgets import QApplication
    tb.show()
    gp = tb.mapToGlobal(QPointF(5, 5)) + QPointF(120, 60)
    ev = QMouseEvent(QEvent.Type.MouseMove, QPointF(125, 65), gp, Qt.MouseButton.NoButton,
                     Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier)
    QApplication.sendEvent(tb, ev)
    QTest.mouseRelease(tb, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(125, 65))
    assert tb.pos() != start
    assert settings.get_point("toolbar/pos") == tb.pos()


def test_position_restored_and_offscreen_position_rejected(env, tmp_path):
    tb, tools, settings = env
    tb.move(200, 150)
    tb._save_position()
    tb2 = FloatingToolbar(tools, AppSettings(settings.path))
    assert tb2.pos() == QPoint(200, 150)
    tb2.close()
    settings.set_point("toolbar/pos", QPoint(-9000, -9000))
    tb3 = FloatingToolbar(tools, AppSettings(settings.path))
    from PySide6.QtGui import QGuiApplication
    geo = QGuiApplication.primaryScreen().availableGeometry()
    assert geo.adjusted(-10, -10, 10, 10).contains(tb3.pos())
    tb3.close()


def test_toolbar_never_leaves_screen_when_resizing(env):
    tb, *_ = env
    from PySide6.QtGui import QGuiApplication
    geo = QGuiApplication.primaryScreen().availableGeometry()
    tb.set_mode(COLLAPSED)
    tb.move(geo.right() - 30, geo.bottom() - 30)
    tb.set_mode(EXPANDED)
    assert tb.frameGeometry().right() <= geo.right() + 6
    assert tb.frameGeometry().bottom() <= geo.bottom() + 6


def test_snap_to_edges(env):
    tb, *_ = env
    from PySide6.QtGui import QGuiApplication
    geo = QGuiApplication.primaryScreen().availableGeometry()
    p = tb._snap(QPoint(geo.left() + 6, geo.top() + 9))
    assert p.x() <= geo.left() + 8 and p.y() <= geo.top() + 8


def test_collapsed_dot_click_restores_last_mode(env):
    tb, *_ = env
    tb.set_mode(EXPANDED)
    tb.set_mode(COLLAPSED)
    QTest.mousePress(tb, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(20, 20))
    QTest.mouseRelease(tb, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(20, 20))
    assert tb.mode == EXPANDED


def test_double_click_toggles_mini_expanded(env):
    tb, *_ = env
    tb.set_mode(MINI)
    QTest.mouseDClick(tb, Qt.MouseButton.LeftButton, Qt.KeyboardModifier.NoModifier, QPoint(3, 3))
    assert tb.mode == EXPANDED


def test_double_click_active_tool_exits_and_next_click_works(env):
    tb, tools, _ = env
    tb.set_mode(EXPANDED)
    tb.set_interact_mode(False)
    tools.tool = "pen"
    events = []
    tb.interactToggled.connect(events.append)
    tb.interactToggled.connect(tb.set_interact_mode)
    QTest.mouseDClick(tb.tool_btns["pen"], Qt.MouseButton.LeftButton,
                      Qt.KeyboardModifier.NoModifier, QPoint(5, 5))
    assert events == [True]
    assert not tb.tool_btns["pen"].isChecked()
    assert tools.tool == "pen"
    tb.tool_btns["pen"].click()
    assert events == [True, False]
    assert tb.tool_btns["pen"].isChecked()


def test_double_click_inactive_tool_does_not_exit(env):
    tb, tools, _ = env
    tb.set_mode(EXPANDED)
    tb.set_interact_mode(False)
    tools.tool = "pen"
    events = []
    tb.interactToggled.connect(events.append)
    QTest.mouseDClick(tb.tool_btns["rect"], Qt.MouseButton.LeftButton,
                      Qt.KeyboardModifier.NoModifier, QPoint(5, 5))
    assert events == []
    assert not tb._interact


def test_tooltips_include_hotkeys_and_descriptions(env):
    tb, *_ = env
    tb.set_interact_mode(True)
    assert "Ctrl+Alt+D" in tb.interact_btn.toolTip()
    assert "Clear" in tb.clear_btn.toolTip() and "Ctrl+Alt+C" in tb.clear_btn.toolTip()
    assert "Screenshot to Canvas" in tb.region_canvas_btn.toolTip()
