"""Canvas mode: a standalone, Paint-like workspace with layers, zoom/pan and export."""
from __future__ import annotations

import os

from PySide6.QtCore import QPointF, QSize, Qt, QTimer, Signal
from PySide6.QtGui import QAction, QColor, QGuiApplication, QKeySequence
from PySide6.QtWidgets import (QCheckBox, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
                               QFormLayout, QFrame, QHBoxLayout, QInputDialog, QLabel, QListWidget,
                               QListWidgetItem, QMainWindow, QMenu, QMessageBox, QPushButton,
                               QSpinBox, QVBoxLayout, QWidget, QColorDialog)

from .. import APP_NAME, __version__
from ..core import io as cbio
from ..core.document import Document, Layer
from ..core.render import render_image
from ..state import PALETTE, AppSettings, ToolSettings
from . import theme
from .surface import DrawSurface
from .widgets import ColorDot, IconButton, MiniSlider, Swatch

RAIL_TOOLS = [
    ("select",      "Select — Move, resize, and edit objects  (V)"),
    ("hand",        "Pan — Drag to pan around the canvas  (Space / middle mouse)"),
    ("pen",         "Pen — Freehand drawing  (P)"),
    ("highlighter", "Highlighter — Semi-transparent marker  (H)"),
    ("eraser",      "Eraser — Erase strokes; hold Ctrl for whole object  (E)"),
    ("line",        "Line — Draw straight lines  (L)"),
    ("arrow",       "Arrow — Draw directional arrows  (A)"),
    ("rect",        "Rectangle — Draw rectangles and squares  (R)"),
    ("ellipse",     "Ellipse — Draw circles and ovals  (O)"),
    ("triangle",    "Triangle — Draw triangles  (U)"),
    ("diamond",     "Diamond — Draw diamonds  (D)"),
    ("text",        "Text — Insert formatted text  (T)"),
]
PAGE_PRESETS = [("Full HD  1920 × 1080", (1920, 1080)), ("4K  3840 × 2160", (3840, 2160)),
                ("HD  1280 × 720", (1280, 720)), ("Square  1080 × 1080", (1080, 1080)),
                ("A4 portrait  794 × 1123", (794, 1123)), ("A4 landscape  1123 × 794", (1123, 794)),
                ("Custom", None)]
EXPORT_FILTERS = "PNG image (*.png);;SVG vector (*.svg);;PDF document (*.pdf);;JPEG image (*.jpg)"
PROJECT_FILTER = "CreativeBoard project (*.cbp)"


# --------------------------------------------------------------------------- #
class CanvasSizeDialog(QDialog):
    def __init__(self, doc: Document, parent=None):
        super().__init__(parent)
        self.setWindowTitle("Canvas size")
        self.setMinimumWidth(340)
        form = QFormLayout()
        self.preset = QComboBox()
        for label, _ in PAGE_PRESETS:
            self.preset.addItem(label)
        self.w = QSpinBox()
        self.h = QSpinBox()
        for sp, v in ((self.w, doc.page_width), (self.h, doc.page_height)):
            sp.setRange(16, 16000)
            sp.setValue(v)
            sp.setSuffix(" px")
        self.transparent = QCheckBox("Transparent background")
        self.transparent.setChecked(doc.background is None)
        self.bg_btn = QPushButton("Background colour…")
        self._bg = QColor(doc.background or "#FFFFFF")
        self.bg_btn.clicked.connect(self._pick_bg)
        self._sync_preset(doc.page_width, doc.page_height)
        self.preset.currentIndexChanged.connect(self._preset_changed)
        form.addRow("Preset", self.preset)
        form.addRow("Width", self.w)
        form.addRow("Height", self.h)
        form.addRow(self.transparent)
        form.addRow(self.bg_btn)
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(box)

    def _sync_preset(self, w, h):
        idx = len(PAGE_PRESETS) - 1
        for i, (_, sz) in enumerate(PAGE_PRESETS):
            if sz == (w, h):
                idx = i
        self.preset.blockSignals(True)
        self.preset.setCurrentIndex(idx)
        self.preset.blockSignals(False)

    def _preset_changed(self, i):
        sz = PAGE_PRESETS[i][1]
        if sz:
            self.w.setValue(sz[0])
            self.h.setValue(sz[1])

    def _pick_bg(self):
        c = QColorDialog.getColor(self._bg, self, "Background colour")
        if c.isValid():
            self._bg = c
            self.transparent.setChecked(False)

    def result_values(self):
        bg = None if self.transparent.isChecked() else self._bg.name()
        return self.w.value(), self.h.value(), bg


class ExportOptionsDialog(QDialog):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle("PNG export options")
        form = QFormLayout()
        self.scale = QComboBox()
        for label, v in (("1×  (original size)", 1.0), ("2×  (sharp / retina)", 2.0), ("3×", 3.0), ("0.5×", 0.5)):
            self.scale.addItem(label, v)
        self.transparent = QCheckBox("Transparent background")
        form.addRow("Scale", self.scale)
        form.addRow(self.transparent)
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        box.accepted.connect(self.accept)
        box.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        lay.addLayout(form)
        lay.addWidget(box)


SHORTCUTS_HTML = """
<h3>Tools</h3>
<p><b>V</b> select · <b>P</b> pen · <b>H</b> highlighter · <b>E</b> eraser · <b>L</b> line · <b>A</b> arrow ·
<b>R</b> rectangle · <b>O</b> ellipse · <b>U</b> triangle · <b>D</b> diamond · <b>T</b> text · <b>K</b> laser</p>
<p><b>1 – 9</b> pick a palette colour</p>
<h3>Drawing</h3>
<p><b>Shift</b> straight line / square / circle / 15° snap · <b>Alt</b> draw shape from centre ·
<b>Ctrl</b> with eraser = erase whole objects</p>
<h3>Edit</h3>
<p>Ctrl+Z undo · Ctrl+Y / Ctrl+Shift+Z redo · Ctrl+A select all · Ctrl+C / X / V copy, cut, paste ·
Ctrl+D duplicate · Del delete · Arrows nudge (Shift = 10 px) · Ctrl+] / [ bring forward / send back</p>
<h3>View</h3>
<p>Ctrl+wheel zoom · wheel / Shift+wheel scroll · Space + drag or middle mouse pan · Ctrl+0 fit ·
Ctrl+1 100% · Ctrl +/- zoom</p>
"""


# --------------------------------------------------------------------------- #
class _LayerRow(QWidget):
    def __init__(self, doc: Document, layer: Layer):
        super().__init__()
        lay = QHBoxLayout(self)
        lay.setContentsMargins(4, 2, 6, 2)
        lay.setSpacing(2)
        eye = IconButton("eye" if layer.visible else "eye_off", "Show / hide", 26, icon_scale=0.68)
        eye.clicked.connect(lambda: doc.set_layer_props(layer, visible=not layer.visible))
        lock = IconButton("lock" if layer.locked else "unlock", "Lock / unlock", 26, icon_scale=0.62)
        lock.clicked.connect(lambda: doc.set_layer_props(layer, locked=not layer.locked))
        name = QLabel(layer.name)
        if not layer.visible:
            name.setObjectName("dim")
        count = QLabel(str(len(layer.items)))
        count.setObjectName("dim")
        lay.addWidget(eye)
        lay.addWidget(lock)
        lay.addSpacing(4)
        lay.addWidget(name, 1)
        lay.addWidget(count)


class LayerPanel(QWidget):
    def __init__(self, doc: Document, parent=None):
        super().__init__(parent)
        self.doc = doc
        self.list = QListWidget()
        self.list.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.list.setMinimumHeight(140)
        self.list.currentRowChanged.connect(self._row_changed)
        self.list.itemDoubleClicked.connect(lambda _: self.rename_active())
        btns = QHBoxLayout()
        btns.setSpacing(2)
        for icon, tip, fn in (("plus", "New layer", lambda: doc.add_layer()),
                              ("copy", "Duplicate layer", lambda: doc.duplicate_layer(doc.active_layer)),
                              ("layers", "Merge down", lambda: doc.merge_down(doc.active_layer)),
                              ("up", "Move layer up", lambda: doc.move_layer(doc.active_layer, 1)),
                              ("down", "Move layer down", lambda: doc.move_layer(doc.active_layer, -1)),
                              ("trash", "Delete layer", lambda: doc.remove_layer(doc.active_layer))):
            b = IconButton(icon, tip, 28, danger=(icon == "trash"))
            b.clicked.connect(lambda _=False, f=fn: f())
            btns.addWidget(b)
        btns.addStretch(1)
        self.opacity = MiniSlider(0, 100, 100, width=150)
        self.opacity.valueChanged.connect(self._opacity_changed)
        self.opacity_label = QLabel("100%")
        self.opacity_label.setObjectName("dim")
        orow = QHBoxLayout()
        orow.addWidget(QLabel("Opacity"))
        orow.addWidget(self.opacity)
        orow.addWidget(self.opacity_label)
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(6)
        lay.addLayout(btns)
        lay.addWidget(self.list, 1)
        lay.addLayout(orow)
        self._timer = QTimer(self)
        self._timer.setSingleShot(True)
        self._timer.setInterval(0)
        self._timer.timeout.connect(self.refresh)
        doc.layers_changed.connect(self._timer.start)
        doc.changed.connect(self._refresh_counts)
        self.refresh()

    def _refresh_counts(self):
        if not self._timer.isActive():
            self._timer.start()

    def refresh(self) -> None:
        doc = self.doc
        self.list.blockSignals(True)
        self.list.clear()
        for layer in reversed(doc.layers):       # top layer first
            item = QListWidgetItem()
            row = _LayerRow(doc, layer)
            item.setSizeHint(QSize(0, 34))
            self.list.addItem(item)
            self.list.setItemWidget(item, row)
        self.list.setCurrentRow(len(doc.layers) - 1 - doc.active_index)
        self.list.blockSignals(False)
        self.opacity.set_value(doc.active_layer.opacity * 100, emit=False)
        self.opacity_label.setText(f"{round(doc.active_layer.opacity * 100)}%")

    def _row_changed(self, row: int) -> None:
        if row >= 0:
            self.doc.set_active(len(self.doc.layers) - 1 - row)
            self.opacity.set_value(self.doc.active_layer.opacity * 100, emit=False)
            self.opacity_label.setText(f"{round(self.doc.active_layer.opacity * 100)}%")

    def _opacity_changed(self, v: float) -> None:
        self.doc.set_layer_props(self.doc.active_layer, opacity=round(v) / 100.0)
        self.opacity_label.setText(f"{round(v)}%")

    def rename_active(self) -> None:
        layer = self.doc.active_layer
        name, ok = QInputDialog.getText(self, "Rename layer", "Layer name:", text=layer.name)
        if ok and name.strip():
            self.doc.set_layer_props(layer, name=name.strip())


# --------------------------------------------------------------------------- #
class PropertiesPanel(QWidget):
    def __init__(self, tools: ToolSettings, parent=None):
        super().__init__(parent)
        self.tools = tools
        lay = QVBoxLayout(self)
        lay.setContentsMargins(0, 0, 0, 0)
        lay.setSpacing(8)
        h = QLabel("COLOUR")
        h.setObjectName("h")
        lay.addWidget(h)
        grid_host = QWidget()
        from PySide6.QtWidgets import QGridLayout
        grid = QGridLayout(grid_host)
        grid.setContentsMargins(0, 0, 0, 0)
        grid.setSpacing(2)
        self.swatches: list[Swatch] = []
        for i, c in enumerate(PALETTE):
            sw = Swatch(c, 30)
            sw.clicked.connect(lambda _=False, col=c: setattr(tools, "color", col))
            grid.addWidget(sw, i // 6, i % 6)
            self.swatches.append(sw)
        custom = IconButton("plus", "Custom colour…", 30, icon_scale=0.55)
        custom.clicked.connect(self._custom)
        self.color_dot = ColorDot(tools.color, 30)
        self.color_dot.clicked.connect(self._custom)
        row = QHBoxLayout()
        row.addWidget(self.color_dot)
        row.addWidget(custom)
        self.hex_label = QLabel(tools.color.upper())
        self.hex_label.setObjectName("dim")
        row.addWidget(self.hex_label)
        row.addStretch(1)
        lay.addWidget(grid_host)
        lay.addLayout(row)

        h2 = QLabel("STROKE")
        h2.setObjectName("h")
        lay.addWidget(h2)
        self.size_label = QLabel("Size")
        self.size_value = QLabel("4")
        self.size_value.setObjectName("dim")
        self.size = MiniSlider(1, 40, 4, width=170)
        self.size.valueChanged.connect(lambda v: setattr(tools, "width", round(v)))
        r = QHBoxLayout()
        r.addWidget(self.size_label)
        r.addStretch(1)
        r.addWidget(self.size_value)
        lay.addLayout(r)
        lay.addWidget(self.size)
        self.op_value = QLabel("100%")
        self.op_value.setObjectName("dim")
        self.opacity = MiniSlider(5, 100, 100, width=170)
        self.opacity.valueChanged.connect(lambda v: setattr(tools, "opacity", round(v) / 100))
        r2 = QHBoxLayout()
        r2.addWidget(QLabel("Opacity"))
        r2.addStretch(1)
        r2.addWidget(self.op_value)
        lay.addLayout(r2)
        lay.addWidget(self.opacity)

        h3 = QLabel("OPTIONS")
        h3.setObjectName("h")
        lay.addWidget(h3)
        opts = QHBoxLayout()
        self.fill_btn = IconButton("rect", "Shape fill: none → tint → solid", 32, accent_checked=False)
        self.fill_btn.clicked.connect(tools.cycle_fill)
        self.bold_btn = IconButton("bold", "Bold text", 32, checkable=True)
        self.bold_btn.clicked.connect(lambda: tools.set_bold(self.bold_btn.isChecked()))
        self.italic_btn = IconButton("italic", "Italic text", 32, checkable=True)
        self.italic_btn.clicked.connect(lambda: tools.set_italic(self.italic_btn.isChecked()))
        for b in (self.fill_btn, self.bold_btn, self.italic_btn):
            opts.addWidget(b)
        opts.addStretch(1)
        lay.addLayout(opts)
        self.whole = QCheckBox("Eraser removes whole objects")
        self.whole.setFocusPolicy(Qt.FocusPolicy.NoFocus)
        self.whole.toggled.connect(tools.set_eraser_whole)
        lay.addWidget(self.whole)
        tools.changed.connect(self.sync)
        tools.tool_changed.connect(lambda _: self.sync("tool"))
        self.sync("tool")

    def _custom(self):
        c = QColorDialog.getColor(QColor(self.tools.color), self, "Choose colour")
        if c.isValid():
            self.tools.color = c.name()

    def sync(self, prop: str = "") -> None:
        t = self.tools
        for sw in self.swatches:
            sw.setChecked(sw.color.lower() == t.color.lower())
        self.color_dot.set_color(t.color)
        self.hex_label.setText(t.color.upper())
        cat = t.width_category(t.tool)
        lo, hi = {"eraser": (4, 120), "text": (10, 140), "highlighter": (6, 70), "laser": (6, 40)}.get(cat, (1, 40))
        self.size.set_range(lo, hi)
        self.size.set_value(t.width, emit=False)
        self.size_value.setText(str(round(t.width)))
        self.size_label.setText("Font size" if t.tool == "text" else
                                "Eraser size" if t.tool == "eraser" else "Size")
        self.opacity.set_value(t.opacity * 100, emit=False)
        self.op_value.setText(f"{round(t.opacity * 100)}%")
        self.fill_btn.set_icon({"none": "rect", "tint": "rect_fill", "solid": "rect_solid"}[t.fill_mode])
        self.bold_btn.setChecked(t.bold)
        self.italic_btn.setChecked(t.italic)
        self.whole.blockSignals(True)
        self.whole.setChecked(t.eraser_whole_objects)
        self.whole.blockSignals(False)


# --------------------------------------------------------------------------- #
class CanvasWindow(QMainWindow):
    closed = Signal()
    overlayRequested = Signal()

    def __init__(self, tools: ToolSettings, settings: AppSettings | None = None,
                 doc: Document | None = None):
        super().__init__()
        self.tools = tools
        self.settings = settings
        self.doc = doc or Document(1920, 1080, "#FFFFFF")
        self._force_close = False
        self.setAcceptDrops(True)
        self.resize(1360, 860)
        self.setMinimumSize(900, 560)

        self.surface = DrawSurface(self.doc, tools, "canvas")
        self.surface.message.connect(lambda m: self.statusBar().showMessage(m, 4000))
        self.surface.view_changed.connect(self._update_zoom_label)
        self.surface.cursor_moved.connect(self._update_coords)
        self.surface.selection_changed.connect(self._selection_changed)
        self.doc.modified_changed.connect(lambda _: self._update_title())
        self.doc.changed.connect(self._history_changed)
        self.doc.layers_changed.connect(self._update_page_label)

        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)
        root.setSpacing(0)
        root.addWidget(self._build_rail())
        mid = QVBoxLayout()
        mid.setSpacing(0)
        mid.addWidget(self._build_topbar())
        mid.addWidget(self.surface, 1)
        root.addLayout(mid, 1)
        root.addWidget(self._build_side_panel())
        self.setCentralWidget(central)
        self._build_menus()
        self._build_statusbar()
        self._update_title()
        self._history_changed()
        self.tools.tool_changed.connect(self._sync_rail)
        self._sync_rail(tools.tool)

    # ------------------------------------------------------------------ #
    # UI construction
    # ------------------------------------------------------------------ #
    def _build_rail(self) -> QWidget:
        rail = QWidget()
        rail.setObjectName("rail")
        rail.setFixedWidth(52)
        lay = QVBoxLayout(rail)
        lay.setContentsMargins(6, 8, 6, 8)
        lay.setSpacing(3)
        self.rail_btns: dict[str, IconButton] = {}
        for name, tip in RAIL_TOOLS:
            b = IconButton(name, tip, 40, checkable=True)
            b.clicked.connect(lambda _=False, n=name: self._pick(n))
            lay.addWidget(b)
            self.rail_btns[name] = b
        lay.addStretch(1)
        ov = IconButton("board", "Switch to Screen Overlay mode", 40)
        ov.clicked.connect(self.overlayRequested)
        lay.addWidget(ov)
        return rail

    def _pick(self, name: str) -> None:
        self.tools.tool = name
        self.surface.setFocus()

    def _sync_rail(self, name: str) -> None:
        for n, b in self.rail_btns.items():
            b.setChecked(n == name)

    def _build_topbar(self) -> QWidget:
        bar = QWidget()
        bar.setObjectName("topbar")
        bar.setFixedHeight(44)
        lay = QHBoxLayout(bar)
        lay.setContentsMargins(10, 4, 10, 4)
        lay.setSpacing(2)
        self.undo_btn = IconButton("undo", "Undo  (Ctrl+Z)", 34)
        self.undo_btn.clicked.connect(self.doc.undo)
        self.redo_btn = IconButton("redo", "Redo  (Ctrl+Y)", 34)
        self.redo_btn.clicked.connect(self.doc.redo)
        lay.addWidget(self.undo_btn)
        lay.addWidget(self.redo_btn)
        lay.addStretch(1)
        self.grid_btn = IconButton("canvas", "Toggle grid", 34, checkable=True)
        self.grid_btn.clicked.connect(self._toggle_grid)
        zo = IconButton("zoom_out", "Zoom out  (Ctrl −)", 34)
        zo.clicked.connect(lambda: self.surface.zoom_by(0.8))
        self.zoom_label = QLabel("100%")
        self.zoom_label.setMinimumWidth(52)
        self.zoom_label.setAlignment(Qt.AlignmentFlag.AlignCenter)
        zi = IconButton("zoom_in", "Zoom in  (Ctrl +)", 34)
        zi.clicked.connect(lambda: self.surface.zoom_by(1.25))
        fit = IconButton("fit", "Fit to window  (Ctrl+0)", 34)
        fit.clicked.connect(self.surface.fit_to_window)
        for w in (self.grid_btn, zo, self.zoom_label, zi, fit):
            lay.addWidget(w)
        return bar

    def _build_side_panel(self) -> QWidget:
        panel = QWidget()
        panel.setObjectName("panel")
        panel.setFixedWidth(262)
        lay = QVBoxLayout(panel)
        lay.setContentsMargins(14, 14, 14, 14)
        lay.setSpacing(10)
        self.props = PropertiesPanel(self.tools)
        lay.addWidget(self.props)
        sep = QFrame()
        sep.setFrameShape(QFrame.Shape.HLine)
        sep.setStyleSheet(f"color: {theme.BORDER}; background: {theme.BORDER}; max-height: 1px;")
        lay.addWidget(sep)
        h = QLabel("LAYERS")
        h.setObjectName("h")
        lay.addWidget(h)
        self.layers_panel = LayerPanel(self.doc)
        lay.addWidget(self.layers_panel, 1)
        return panel

    def _build_statusbar(self) -> None:
        sb = self.statusBar()
        sb.setSizeGripEnabled(False)
        self.coord_label = QLabel("")
        self.page_label = QLabel("")
        self.sel_label = QLabel("")
        for w in (self.sel_label, self.coord_label, self.page_label):
            w.setObjectName("dim")
            w.setMinimumWidth(110)
            sb.addPermanentWidget(w)
        self._update_page_label()
        sb.showMessage("Ready — pick a tool on the left and start drawing", 6000)

    def _act(self, menu: QMenu, text: str, slot, shortcut: str | QKeySequence.StandardKey | None = None,
             checkable=False) -> QAction:
        a = QAction(text, self)
        if shortcut:
            a.setShortcut(QKeySequence(shortcut))
        a.setCheckable(checkable)
        a.triggered.connect(lambda _=False: slot())
        menu.addAction(a)
        return a

    def _build_menus(self) -> None:
        mb = self.menuBar()
        f = mb.addMenu("&File")
        self._act(f, "New…", self.new_document, "Ctrl+N")
        self._act(f, "Open…", self.open_file, "Ctrl+O")
        self.recent_menu = f.addMenu("Open recent")
        f.addSeparator()
        self._act(f, "Save", self.save, "Ctrl+S")
        self._act(f, "Save as…", self.save_as, "Ctrl+Shift+S")
        f.addSeparator()
        ex = f.addMenu("Export")
        self._act(ex, "PNG image…", lambda: self.export_dialog(".png"), "Ctrl+E")
        self._act(ex, "SVG vector…", lambda: self.export_dialog(".svg"))
        self._act(ex, "PDF document…", lambda: self.export_dialog(".pdf"))
        self._act(ex, "JPEG image…", lambda: self.export_dialog(".jpg"))
        self._act(f, "Copy image to clipboard", self.copy_image, "Ctrl+Shift+C")
        f.addSeparator()
        self._act(f, "Close", self.close, "Ctrl+W")
        self._refresh_recent()

        e = mb.addMenu("&Edit")
        s = self.surface
        self._act(e, "Undo\tCtrl+Z", self.doc.undo)
        self._act(e, "Redo\tCtrl+Y", self.doc.redo)
        e.addSeparator()
        self._act(e, "Cut\tCtrl+X", s.cut_selection)
        self._act(e, "Copy\tCtrl+C", s.copy_selection)
        self._act(e, "Paste\tCtrl+V", s.paste)
        self._act(e, "Duplicate\tCtrl+D", s.duplicate_selection)
        self._act(e, "Delete\tDel", s.delete_selection)
        self._act(e, "Select all\tCtrl+A", s.select_all)
        e.addSeparator()
        ar = e.addMenu("Arrange")
        self._act(ar, "Bring to front\tCtrl+Shift+]", lambda: s.arrange("front"))
        self._act(ar, "Bring forward\tCtrl+]", lambda: s.arrange("forward"))
        self._act(ar, "Send backward\tCtrl+[", lambda: s.arrange("backward"))
        self._act(ar, "Send to back\tCtrl+Shift+[", lambda: s.arrange("back"))
        self._act(e, "Move selection to active layer", self.move_selection_to_active_layer)

        v = mb.addMenu("&View")
        self._act(v, "Zoom in\tCtrl +", lambda: s.zoom_by(1.25))
        self._act(v, "Zoom out\tCtrl −", lambda: s.zoom_by(0.8))
        self._act(v, "Actual size (100%)\tCtrl+1", lambda: s.set_zoom(1.0))
        self._act(v, "Fit to window\tCtrl+0", s.fit_to_window)
        v.addSeparator()
        self._act(v, "Toggle grid", lambda: self._toggle_grid(not self.surface.show_grid))

        c = mb.addMenu("&Canvas")
        self._act(c, "Canvas size & background…", self.canvas_size_dialog)
        self._act(c, "Fit canvas to drawing", self.fit_canvas_to_content)
        c.addSeparator()
        self._act(c, "Clear active layer", lambda: self.doc.clear_layer())
        self._act(c, "Clear everything", lambda: self.doc.clear_all())

        l = mb.addMenu("&Layer")
        self._act(l, "New layer", lambda: self.doc.add_layer())
        self._act(l, "Duplicate layer", lambda: self.doc.duplicate_layer(self.doc.active_layer))
        self._act(l, "Rename layer…", self.layers_panel.rename_active)
        self._act(l, "Merge down", lambda: self.doc.merge_down(self.doc.active_layer))
        self._act(l, "Delete layer", lambda: self.doc.remove_layer(self.doc.active_layer))

        m = mb.addMenu("&Mode")
        self._act(m, "Screen Overlay mode", self.overlayRequested.emit)

        h = mb.addMenu("&Help")
        self._act(h, "Keyboard shortcuts", self.show_shortcuts, "F1")
        self._act(h, f"About {APP_NAME}", self.show_about)

    # ------------------------------------------------------------------ #
    # status / title
    # ------------------------------------------------------------------ #
    def _update_title(self) -> None:
        name = os.path.basename(self.doc.path) if self.doc.path else "Untitled"
        self.setWindowTitle(f"{name}{'*' if self.doc.modified else ''} — {APP_NAME} Canvas")

    def _update_zoom_label(self) -> None:
        self.zoom_label.setText(f"{round(self.surface.view.zoom * 100)}%")

    def _update_coords(self, pt: QPointF) -> None:
        self.coord_label.setText(f"{int(pt.x())}, {int(pt.y())} px")

    def _update_page_label(self) -> None:
        self.page_label.setText(f"{self.doc.page_width} × {self.doc.page_height}")
        self.surface.invalidate()
        self.surface.update()

    def _selection_changed(self) -> None:
        n = len(self.surface.selection)
        self.sel_label.setText(f"{n} selected" if n else "")
        if n == 1 and self.tools.tool == "select":
            it = self.surface.selection[0]
            self.tools.color = it.color      # style panel follows the selection

    def _history_changed(self) -> None:
        self.undo_btn.setEnabled(self.doc.undo_stack.can_undo)
        self.redo_btn.setEnabled(self.doc.undo_stack.can_redo)
        self.undo_btn.setToolTip(f"Undo {self.doc.undo_stack.undo_text}  (Ctrl+Z)".replace("  ", " ", 0))
        self.redo_btn.setToolTip(f"Redo {self.doc.undo_stack.redo_text}  (Ctrl+Y)")

    def _toggle_grid(self, on: bool) -> None:
        self.surface.show_grid = bool(on)
        self.grid_btn.setChecked(bool(on))
        self.surface.update()

    # ------------------------------------------------------------------ #
    # file operations
    # ------------------------------------------------------------------ #
    def force_close(self) -> None:
        """Mark the window for unconditional close (no save prompt on the next closeEvent)."""
        self._force_close = True

    def load_background_image(self, image: "QPixmap") -> None:
        """Load *image* as an editable background for the canvas.

        The document is resized to match the pixmap dimensions, the colour
        background is cleared, and ``doc.background_image`` is set so that
        :py:class:`DrawSurface` and :py:func:`render_image` both paint it.
        All existing drawing tools work on top of it immediately.
        """
        from PySide6.QtGui import QPixmap as _QPixmap  # local import keeps module-level clean
        w, h = image.width(), image.height()
        if w < 1 or h < 1:
            return
        new_doc = __import__("creativeboard.core.document", fromlist=["Document"]).Document(
            w, h, None)
        new_doc.background_image = image
        self.doc.replace_with(new_doc)
        self.surface.set_selection([])
        self.surface.fit_to_window()
        self._update_title()
        self._update_page_label()

    def maybe_save(self) -> bool:
        """True if it is OK to discard / replace the current document."""
        if not self.doc.modified:
            return True
        box = QMessageBox(self)
        box.setWindowTitle(APP_NAME)
        box.setText("Save changes to this drawing?")
        box.setInformativeText("Your changes will be lost if you don't save them.")
        box.setStandardButtons(QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
                               | QMessageBox.StandardButton.Cancel)
        box.setDefaultButton(QMessageBox.StandardButton.Save)
        r = box.exec()
        if r == QMessageBox.StandardButton.Save:
            return self.save()
        return r == QMessageBox.StandardButton.Discard

    def new_document(self, width: int | None = None, height: int | None = None,
                     background: str | None | bool = False, ask: bool = True) -> bool:
        if ask and not self.maybe_save():
            return False
        w = width or self.doc.page_width
        h = height or self.doc.page_height
        bg = "#FFFFFF" if background is False else background
        self.doc.replace_with(Document(w, h, bg))
        self.surface.set_selection([])
        self.surface.fit_to_window()
        self._update_title()
        self._update_page_label()
        return True

    def open_file(self, path: str | None = None) -> bool:
        if path is None:
            if not self.maybe_save():
                return False
            path, _ = QFileDialog.getOpenFileName(self, "Open project", self._last_dir(), PROJECT_FILTER)
            if not path:
                return False
        elif self.doc.modified and not self.maybe_save():
            return False
        try:
            loaded = cbio.load_project(path)
        except cbio.ProjectError as e:
            QMessageBox.warning(self, APP_NAME, str(e))
            return False
        self.doc.replace_with(loaded)
        self.surface.set_selection([])
        self.surface.fit_to_window()
        self._add_recent(path)
        self._update_title()
        self._update_page_label()
        self.statusBar().showMessage(f"Opened {os.path.basename(path)}", 4000)
        return True

    def save(self) -> bool:
        return self.save_as() if not self.doc.path else self._save_to(self.doc.path)

    def save_as(self, path: str | None = None) -> bool:
        if path is None:
            suggested = self.doc.path or os.path.join(self._last_dir(), "Untitled.cbp")
            path, _ = QFileDialog.getSaveFileName(self, "Save project", suggested, PROJECT_FILTER)
            if not path:
                return False
        return self._save_to(path)

    def _save_to(self, path: str) -> bool:
        try:
            cbio.save_project(self.doc, path)
        except OSError as e:
            QMessageBox.warning(self, APP_NAME, f"Could not save the project:\n{e}")
            return False
        self._add_recent(self.doc.path)
        self._update_title()
        self.statusBar().showMessage(f"Saved {os.path.basename(self.doc.path)}", 3000)
        return True

    def export_dialog(self, ext: str = ".png") -> bool:
        base = os.path.splitext(os.path.basename(self.doc.path or "Untitled"))[0]
        flt = {".png": 0, ".svg": 1, ".pdf": 2, ".jpg": 3}[ext]
        filters = EXPORT_FILTERS.split(";;")
        path, chosen = QFileDialog.getSaveFileName(self, "Export", os.path.join(self._last_dir(), base + ext),
                                                   ";;".join(filters), filters[flt])
        if not path:
            return False
        if not os.path.splitext(path)[1]:
            path += {"PNG": ".png", "SVG": ".svg", "PDF": ".pdf", "JPE": ".jpg"}.get(chosen[:3], ".png")
        scale, transparent = 1.0, False
        if path.lower().endswith(".png"):
            dlg = ExportOptionsDialog(self)
            if dlg.exec() != QDialog.DialogCode.Accepted:
                return False
            scale, transparent = dlg.scale.currentData(), dlg.transparent.isChecked()
        return self.export_to(path, scale=scale, transparent=transparent)

    def export_to(self, path: str, scale: float = 1.0, transparent: bool = False) -> bool:
        self.surface.commit_text()
        try:
            if path.lower().endswith(".png"):
                cbio.export_png(self.doc, path, scale, transparent)
            else:
                cbio.export_any(self.doc, path)
        except (OSError, ValueError) as e:
            QMessageBox.warning(self, APP_NAME, f"Export failed:\n{e}")
            return False
        self.statusBar().showMessage(f"Exported {os.path.basename(path)}", 4000)
        return True

    def copy_image(self) -> None:
        QGuiApplication.clipboard().setImage(render_image(self.doc))
        self.statusBar().showMessage("Image copied to clipboard", 3000)

    def _last_dir(self) -> str:
        d = self.settings.get("canvas/last_dir") if self.settings else None
        return d if d and os.path.isdir(d) else os.path.expanduser("~")

    def _add_recent(self, path: str | None) -> None:
        if not path or not self.settings:
            return
        self.settings.set("canvas/last_dir", os.path.dirname(path))
        rec = [p for p in self.settings.get_list("canvas/recent") if p != path]
        self.settings.set("canvas/recent", ([path] + rec)[:8])
        self.settings.sync()
        self._refresh_recent()

    def _refresh_recent(self) -> None:
        self.recent_menu.clear()
        recent = [p for p in (self.settings.get_list("canvas/recent") if self.settings else []) if os.path.exists(p)]
        for p in recent:
            self.recent_menu.addAction(os.path.basename(p), lambda _=False, pp=p: self.open_file(pp))
        self.recent_menu.setEnabled(bool(recent))

    # ------------------------------------------------------------------ #
    # canvas / layer helpers
    # ------------------------------------------------------------------ #
    def canvas_size_dialog(self) -> None:
        dlg = CanvasSizeDialog(self.doc, self)
        if dlg.exec() == QDialog.DialogCode.Accepted:
            w, h, bg = dlg.result_values()
            self.doc.set_page(w, h, bg)
            self.surface.fit_to_window()

    def fit_canvas_to_content(self, padding: int = 40) -> None:
        b = self.doc.content_bounds()
        if b.isNull():
            return
        dx, dy = padding - b.left(), padding - b.top()
        w, h = int(b.width() + 2 * padding), int(b.height() + 2 * padding)
        with self.doc.macro("Fit canvas to drawing"):
            items = self.doc.all_items()
            if items:
                self.doc.change_items(items, lambda i: i.translate(dx, dy), "Move")
            self.doc.set_page(w, h)
        self.surface.fit_to_window()

    def move_selection_to_active_layer(self) -> None:
        items = list(self.surface.selection)
        if items:
            self.doc.move_items_to_layer(items, self.doc.active_layer)

    # ------------------------------------------------------------------ #
    def show_shortcuts(self) -> None:
        d = QDialog(self)
        d.setWindowTitle("Keyboard shortcuts")
        d.setMinimumWidth(560)
        lay = QVBoxLayout(d)
        lab = QLabel(SHORTCUTS_HTML)
        lab.setWordWrap(True)
        lab.setTextFormat(Qt.TextFormat.RichText)
        lay.addWidget(lab)
        box = QDialogButtonBox(QDialogButtonBox.StandardButton.Close)
        box.rejected.connect(d.reject)
        box.button(QDialogButtonBox.StandardButton.Close).clicked.connect(d.accept)
        lay.addWidget(box)
        d.exec()

    def show_about(self) -> None:
        QMessageBox.about(self, f"About {APP_NAME}",
                          f"<h3>{APP_NAME} {__version__}</h3>"
                          "<p>Screen annotation and a modern drawing canvas.</p>"
                          "<p>Version 1 — fully local, no AI, no accounts, no telemetry.</p>")

    # ------------------------------------------------------------------ #
    def closeEvent(self, e):
        self.surface.commit_text()
        if self._force_close:
            e.accept()
            self.closed.emit()
            return
        if self.maybe_save():
            e.accept()
            self.closed.emit()
        else:
            e.ignore()

    def showEvent(self, e):
        super().showEvent(e)
        self.surface.setFocus()

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() and any(u.toLocalFile().lower().endswith(".cbp") for u in e.mimeData().urls()):
            e.acceptProposedAction()

    def dropEvent(self, e):
        for u in e.mimeData().urls():
            if u.toLocalFile().lower().endswith(".cbp"):
                self.open_file(u.toLocalFile())
                break
