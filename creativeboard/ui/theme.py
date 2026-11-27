"""Visual identity: colours, fonts, global stylesheet."""
from __future__ import annotations

from PySide6.QtGui import QColor, QFont

# Surfaces
BG = "#1B1C21"
BG_RAISED = "#23252B"
BG_HOVER = "#2E3038"
BG_PRESSED = "#383B45"
BORDER = "#34363F"
WORKSPACE = "#14151A"
# Content
TEXT = "#ECEEF3"
TEXT_DIM = "#9AA0AE"
ACCENT = "#6C8CFF"
ACCENT_HOVER = "#869FFF"
ACCENT_SOFT = "rgba(108, 140, 255, 55)"
GOOD = "#3DDC97"
DANGER = "#FF5C6C"

FONT_FAMILY = "Segoe UI Variable Text"
FONT_FALLBACKS = ["Segoe UI", "Inter", "Roboto", "Helvetica Neue", "Arial"]


def ui_font(size: float = 9.5, bold: bool = False) -> QFont:
    f = QFont(FONT_FAMILY)
    f.setFamilies([FONT_FAMILY] + FONT_FALLBACKS)
    f.setPointSizeF(size)
    f.setBold(bold)
    return f


def qcolor(hexstr: str) -> QColor:
    return QColor(hexstr)


STYLESHEET = f"""
* {{ font-family: "{FONT_FAMILY}", "Segoe UI", "Inter", "Roboto", sans-serif; }}
QToolTip {{ background: {BG_RAISED}; color: {TEXT}; border: 1px solid {BORDER};
           padding: 4px 8px; border-radius: 6px; }}
QMainWindow, QDialog {{ background: {BG}; color: {TEXT}; }}
QWidget#panel, QWidget#rail, QWidget#topbar {{ background: {BG}; }}
QLabel {{ color: {TEXT}; }}
QLabel#dim {{ color: {TEXT_DIM}; }}
QLabel#h {{ color: {TEXT_DIM}; font-size: 11px; font-weight: 600; letter-spacing: 1px; }}
QStatusBar {{ background: {BG}; color: {TEXT_DIM}; border-top: 1px solid {BORDER}; }}
QStatusBar::item {{ border: none; }}
QMenuBar {{ background: {BG}; color: {TEXT}; padding: 2px 6px; border-bottom: 1px solid {BORDER}; }}
QMenuBar::item {{ padding: 5px 10px; border-radius: 6px; background: transparent; }}
QMenuBar::item:selected {{ background: {BG_HOVER}; }}
QMenu {{ background: {BG_RAISED}; color: {TEXT}; border: 1px solid {BORDER};
        border-radius: 10px; padding: 6px; }}
QMenu::item {{ padding: 7px 28px 7px 14px; border-radius: 6px; }}
QMenu::item:selected {{ background: {BG_HOVER}; }}
QMenu::item:disabled {{ color: #5E6270; }}
QMenu::separator {{ height: 1px; background: {BORDER}; margin: 6px 8px; }}
QPushButton {{ background: {BG_RAISED}; color: {TEXT}; border: 1px solid {BORDER};
              border-radius: 8px; padding: 7px 16px; }}
QPushButton:hover {{ background: {BG_HOVER}; }}
QPushButton:pressed {{ background: {BG_PRESSED}; }}
QPushButton:default {{ background: {ACCENT}; border-color: {ACCENT}; color: white; }}
QPushButton:default:hover {{ background: {ACCENT_HOVER}; }}
QLineEdit, QSpinBox, QComboBox {{ background: {BG_RAISED}; color: {TEXT};
              border: 1px solid {BORDER}; border-radius: 8px; padding: 6px 8px;
              selection-background-color: {ACCENT}; }}
QLineEdit:focus, QSpinBox:focus, QComboBox:focus {{ border-color: {ACCENT}; }}
QComboBox QAbstractItemView {{ background: {BG_RAISED}; color: {TEXT}; border: 1px solid {BORDER};
              selection-background-color: {BG_HOVER}; }}
QCheckBox {{ color: {TEXT}; spacing: 8px; }}
QSlider::groove:horizontal {{ height: 4px; background: {BORDER}; border-radius: 2px; }}
QSlider::sub-page:horizontal {{ background: {ACCENT}; border-radius: 2px; }}
QSlider::handle:horizontal {{ background: white; width: 14px; height: 14px; margin: -5px 0;
              border-radius: 7px; }}
QSlider::handle:horizontal:hover {{ background: {ACCENT_HOVER}; }}
QScrollBar:vertical {{ background: transparent; width: 10px; margin: 2px; }}
QScrollBar::handle:vertical {{ background: {BORDER}; border-radius: 4px; min-height: 30px; }}
QScrollBar::handle:vertical:hover {{ background: #4A4D59; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; width: 0; }}
QListWidget {{ background: transparent; border: none; outline: none; }}
QListWidget::item {{ border-radius: 8px; margin: 1px 0; }}
QListWidget::item:selected {{ background: {ACCENT_SOFT}; }}
QListWidget::item:hover:!selected {{ background: {BG_HOVER}; }}
QSplitter::handle {{ background: {BORDER}; }}
"""
