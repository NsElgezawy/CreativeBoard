import pytest
from PySide6.QtCore import QPoint

from creativeboard.platform.winapi import (MOD_ALT, MOD_CONTROL, MOD_SHIFT, HotkeyManager, parse_hotkey,
                                           set_click_through)
from creativeboard.state import AppSettings, ToolSettings


def test_parse_hotkey():
    assert parse_hotkey("Ctrl+Alt+D") == (MOD_CONTROL | MOD_ALT, ord("D"))
    assert parse_hotkey("ctrl+shift+f5") == (MOD_CONTROL | MOD_SHIFT, 0x74)
    assert parse_hotkey("Alt+Space")[1] == 0x20
    for bad in ("D", "Ctrl+", "Foo+D", "Ctrl+Alt+Nope", "Shift"):
        with pytest.raises(ValueError):
            parse_hotkey(bad)


def test_hotkey_manager_is_safe_off_windows():
    hm = HotkeyManager()
    assert hm.register("x", "Ctrl+Alt+D", lambda: None) in (True, False)
    hm.unregister_all()


def test_settings_roundtrip(tmp_path):
    path = str(tmp_path / "s.ini")
    s = AppSettings(path)
    s.set_point("toolbar/pos", QPoint(120, 45))
    s.set("a/bool", True)
    s.set("a/list", ["x", "y"])
    s.sync()
    s2 = AppSettings(path)
    assert s2.get_point("toolbar/pos") == QPoint(120, 45)
    assert s2.get_bool("a/bool") is True
    assert s2.get_list("a/list") == ["x", "y"]
    assert s2.get_point("missing") is None
    assert s2.get_int("nope", 7) == 7


def test_tool_settings_persist(tmp_path):
    s = AppSettings(str(tmp_path / "s.ini"))
    t = ToolSettings(s)
    t.tool = "highlighter"
    t.color = "#123456"
    t.width = 33
    t.tool = "pen"
    t.color = "#654321"
    t.set_fill_mode("solid")
    t.save()
    t2 = ToolSettings(AppSettings(str(tmp_path / "s.ini")))
    assert t2.tool == "pen" and t2.color == "#654321" and t2.fill_mode == "solid"
    assert t2.color_for("highlighter") == "#123456" and t2.width_for("highlighter") == 33


def test_tool_settings_validation():
    t = ToolSettings()
    with pytest.raises(ValueError):
        t.tool = "laserbeam"
    t.width = 99999
    assert t.width == 200
    t.width = -5
    assert t.width == 1
    t.opacity = 0
    assert t.opacity >= 0.05
    assert t.cycle_fill() == "tint" and t.cycle_fill() == "solid" and t.cycle_fill() == "none"
    assert t.fill_color("#ff0000") is None
    t.set_fill_mode("tint")
    assert t.fill_color("#ff0000").startswith("#4d")   # ~30% alpha


def test_recent_colours_tracks_custom_only():
    t = ToolSettings()
    t.color = "#E53935"       # palette colour
    assert t.recent_colors == []
    t.color = "#123123"
    t.color = "#321321"
    assert t.recent_colors[:2] == ["#321321", "#123123"]
