"""The drawing document: a stack of layers holding vector items."""
from __future__ import annotations

import uuid
from typing import Iterable

from PySide6.QtCore import QObject, QPointF, QRectF, Signal
from PySide6.QtGui import QColor, QPixmap

from . import commands as C
from .items import Item, item_from_dict

FORMAT_NAME = "creativeboard"
FORMAT_VERSION = 1


class Layer:
    def __init__(self, name: str = "Layer", layer_id: str | None = None):
        self.id = layer_id or uuid.uuid4().hex[:10]
        self.name = name
        self.visible = True
        self.locked = False
        self.opacity = 1.0
        self.items: list[Item] = []

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "visible": self.visible, "locked": self.locked,
                "opacity": round(self.opacity, 3), "items": [i.to_dict() for i in self.items]}

    @staticmethod
    def from_dict(d: dict) -> "Layer":
        layer = Layer(d.get("name", "Layer"), d.get("id"))
        layer.visible = bool(d.get("visible", True))
        layer.locked = bool(d.get("locked", False))
        layer.opacity = float(d.get("opacity", 1.0))
        layer.items = [item_from_dict(i) for i in d.get("items", [])]
        return layer


class Document(QObject):
    changed = Signal()         # anything visible changed -> repaint
    layers_changed = Signal()  # layer list, order, flags, active layer, page
    modified_changed = Signal(bool)

    def __init__(self, width: int = 1920, height: int = 1080, background: str | None = "#FFFFFF",
                 parent=None):
        super().__init__(parent)
        self.page_width = int(width)
        self.page_height = int(height)
        self.background: str | None = (
            QColor(background).name(QColor.NameFormat.HexRgb) if background else None)
        self.layers: list[Layer] = [Layer("Layer 1")]
        self.active_index = 0
        self.path: str | None = None
        self._was_clean = True
        self.background_image: QPixmap | None = None   # runtime-only; not persisted to .cbp
        self.undo_stack = C.UndoStack(on_change=self._on_stack)

    # -- notifications --------------------------------------------------- #
    def _on_stack(self, cmd) -> None:
        if cmd is not None and getattr(cmd, "structural", False):
            self.layers_changed.emit()
        self.changed.emit()
        self._emit_modified()

    def _emit_modified(self) -> None:
        clean = self.undo_stack.is_clean
        if clean != self._was_clean:
            self._was_clean = clean
            self.modified_changed.emit(not clean)

    @property
    def modified(self) -> bool:
        return not self.undo_stack.is_clean

    def mark_saved(self) -> None:
        self.undo_stack.set_clean()
        self._emit_modified()

    # -- basic info ------------------------------------------------------ #
    @property
    def page_rect(self) -> QRectF:
        return QRectF(0, 0, self.page_width, self.page_height)

    @property
    def active_layer(self) -> Layer:
        self.active_index = max(0, min(self.active_index, len(self.layers) - 1))
        return self.layers[self.active_index]

    def set_active(self, index: int) -> None:
        index = max(0, min(index, len(self.layers) - 1))
        if index != self.active_index:
            self.active_index = index
            self.layers_changed.emit()

    def all_items(self) -> list[Item]:
        return [i for layer in self.layers for i in layer.items]

    def item_count(self) -> int:
        return sum(len(layer.items) for layer in self.layers)

    def find_layer(self, item: Item) -> Layer | None:
        for layer in self.layers:
            for i in layer.items:
                if i is item:
                    return layer
        return None

    def contains(self, item: Item) -> bool:
        return self.find_layer(item) is not None

    def content_bounds(self) -> QRectF:
        rect = QRectF()
        for layer in self.layers:
            for i in layer.items:
                rect = rect.united(i.bounds()) if not rect.isNull() else QRectF(i.bounds())
        return rect

    # -- history --------------------------------------------------------- #
    def undo(self) -> bool:
        return self.undo_stack.undo()

    def redo(self) -> bool:
        return self.undo_stack.redo()

    def macro(self, text: str):
        return self.undo_stack.macro(text)

    # -- item operations (all undoable) ---------------------------------- #
    def add_items(self, items: Iterable[Item], layer: Layer | None = None, text: str = "Draw") -> None:
        items = list(items)
        if not items:
            return
        layer = layer or self.active_layer
        self.undo_stack.push(C.AddItems(layer, items, text))

    def add_item(self, item: Item, layer: Layer | None = None, text: str = "Draw") -> None:
        self.add_items([item], layer, text)

    def set_layer_items(self, layer: Layer, new_items: list[Item], text: str = "Edit",
                        applied: bool = False, before: list[Item] | None = None) -> None:
        before = list(before if before is not None else layer.items)
        self.undo_stack.push(C.SetLayerItems(layer, before, new_items, text), applied=applied)

    def delete_items(self, items: Iterable[Item]) -> None:
        ids = {id(i) for i in items}
        with self.macro("Delete"):
            for layer in self.layers:
                if any(id(i) in ids for i in layer.items):
                    self.set_layer_items(layer, [i for i in layer.items if id(i) not in ids], "Delete")

    def commit_change(self, items: list[Item], before: list[dict], text: str = "Change") -> bool:
        """Record an in-place modification that has *already* been applied."""
        after = [i.state() for i in items]
        if after == before:
            return False
        self.undo_stack.push(C.ChangeItems(items, before, after, text), applied=True)
        return True

    def change_items(self, items: list[Item], mutate, text: str = "Change") -> bool:
        """Run *mutate(item)* on each item and record one undo step."""
        items = list(items)
        before = [i.state() for i in items]
        for i in items:
            mutate(i)
            i._invalidate()
        return self.commit_change(items, before, text)

    def clear_layer(self, layer: Layer | None = None) -> None:
        layer = layer or self.active_layer
        if layer.items:
            self.set_layer_items(layer, [], "Clear layer")

    def clear_all(self) -> None:
        with self.macro("Clear all"):
            for layer in self.layers:
                if layer.items:
                    self.set_layer_items(layer, [], "Clear")

    def move_items_to_layer(self, items: list[Item], target: Layer) -> None:
        ids = {id(i) for i in items}
        with self.macro("Move to layer"):
            for layer in self.layers:
                if layer is target:
                    continue
                moving = [i for i in layer.items if id(i) in ids]
                if moving:
                    self.set_layer_items(layer, [i for i in layer.items if id(i) not in ids], "Move")
            already = {id(i) for i in target.items}
            extra = [i for i in items if id(i) not in already]
            if extra:
                self.set_layer_items(target, target.items + extra, "Move")

    def reorder_items(self, items: list[Item], how: str) -> None:
        """how: 'front', 'back', 'forward', 'backward' (within each item's layer)."""
        ids = {id(i) for i in items}
        with self.macro("Arrange"):
            for layer in self.layers:
                sel = [i for i in layer.items if id(i) in ids]
                if not sel:
                    continue
                rest = [i for i in layer.items if id(i) not in ids]
                cur = layer.items
                if how == "front":
                    new = rest + sel
                elif how == "back":
                    new = sel + rest
                else:
                    new = list(cur)
                    idxs = [k for k, i in enumerate(new) if id(i) in ids]
                    if how == "forward":
                        for k in reversed(idxs):
                            if k + 1 < len(new) and id(new[k + 1]) not in ids:
                                new[k], new[k + 1] = new[k + 1], new[k]
                    else:
                        for k in idxs:
                            if k - 1 >= 0 and id(new[k - 1]) not in ids:
                                new[k], new[k - 1] = new[k - 1], new[k]
                if [id(i) for i in new] != [id(i) for i in cur]:
                    self.set_layer_items(layer, new, "Arrange")

    # -- layer operations -------------------------------------------------- #
    def add_layer(self, name: str | None = None, index: int | None = None) -> Layer:
        layer = Layer(name or self._next_layer_name())
        if index is None:
            index = self.active_index + 1
        self.undo_stack.push(C.AddLayer(self, layer, max(0, min(index, len(self.layers)))))
        return layer

    def _next_layer_name(self) -> str:
        n = len(self.layers) + 1
        names = {l.name for l in self.layers}
        while f"Layer {n}" in names:
            n += 1
        return f"Layer {n}"

    def remove_layer(self, layer: Layer) -> bool:
        if len(self.layers) <= 1:
            self.clear_layer(layer)
            return False
        self.undo_stack.push(C.RemoveLayer(self, layer))
        return True

    def duplicate_layer(self, layer: Layer) -> Layer:
        dup = Layer(layer.name + " copy")
        dup.visible, dup.locked, dup.opacity = layer.visible, layer.locked, layer.opacity
        dup.items = [i.clone() for i in layer.items]
        idx = self.layers.index(layer) + 1
        self.undo_stack.push(C.AddLayer(self, dup, idx, "Duplicate layer"))
        return dup

    def merge_down(self, layer: Layer) -> bool:
        idx = self.layers.index(layer)
        if idx == 0:
            return False
        below = self.layers[idx - 1]
        with self.macro("Merge layer"):
            self.set_layer_items(below, below.items + list(layer.items), "Merge")
            self.undo_stack.push(C.RemoveLayer(self, layer))
        return True

    def move_layer(self, layer: Layer, delta: int) -> bool:
        src = self.layers.index(layer)
        dst = src + delta
        if dst < 0 or dst >= len(self.layers):
            return False
        self.undo_stack.push(C.MoveLayer(self, src, dst))
        return True

    def set_layer_props(self, layer: Layer, **props) -> None:
        before = {k: getattr(layer, k) for k in props}
        if before == props:
            return
        text = "Rename layer" if "name" in props else "Layer properties"
        self.undo_stack.push(C.LayerProps(layer, before, props, text))

    # -- page -------------------------------------------------------------- #
    def set_page(self, width: int, height: int, background: str | None | bool = False) -> None:
        if background is False:
            bg = self.background
        else:
            bg = QColor(background).name(QColor.NameFormat.HexRgb) if background else None
        before = (self.page_width, self.page_height, self.background)
        after = (int(width), int(height), bg)
        if before != after:
            self.undo_stack.push(C.SetPage(self, before, after))

    # -- queries ----------------------------------------------------------- #
    def hit_test(self, pt: QPointF, tol: float = 4.0, include_locked: bool = False) -> Item | None:
        for layer in reversed(self.layers):
            if not layer.visible or (layer.locked and not include_locked):
                continue
            for item in reversed(layer.items):
                if item.hit_test(pt, tol):
                    return item
        return None

    def items_in_rect(self, rect: QRectF) -> list[Item]:
        out = []
        for layer in self.layers:
            if not layer.visible or layer.locked:
                continue
            for item in layer.items:
                if rect.intersects(item.bounds()):
                    out.append(item)
        return out

    def is_editable(self, item: Item) -> bool:
        layer = self.find_layer(item)
        return layer is not None and layer.visible and not layer.locked

    # -- (de)serialisation ------------------------------------------------- #
    def to_dict(self) -> dict:
        return {
            "format": FORMAT_NAME, "version": FORMAT_VERSION,
            "page": {"width": self.page_width, "height": self.page_height,
                     "background": self.background},
            "active_layer": self.active_index,
            "layers": [l.to_dict() for l in self.layers],
        }

    @staticmethod
    def from_dict(d: dict) -> "Document":
        if d.get("format") != FORMAT_NAME:
            raise ValueError("Not a CreativeBoard project")
        if int(d.get("version", 0)) > FORMAT_VERSION:
            raise ValueError("This project was made with a newer version of CreativeBoard")
        page = d.get("page", {})
        bg = page.get("background", "#FFFFFF")
        if bg is not None:
            bg = QColor(bg).name(QColor.NameFormat.HexRgb)
        doc = Document(int(page.get("width", 1920)), int(page.get("height", 1080)), bg)
        layers = [Layer.from_dict(l) for l in d.get("layers", [])]
        doc.layers = layers or [Layer("Layer 1")]
        doc.active_index = max(0, min(int(d.get("active_layer", 0)), len(doc.layers) - 1))
        return doc

    def clone_with_background(self, background: str | None) -> "Document":
        """Return a new Document with the same layers/page but a different background colour.

        The ``background_image`` of the clone is *not* copied — it is always ``None``.
        Used by :py:meth:`send_to_canvas` so raw dict manipulation stays out of ``app.py``.
        """
        d = self.to_dict()
        d["page"]["background"] = background
        return Document.from_dict(d)

    def replace_with(self, other: "Document") -> None:
        """Adopt *other*'s content in place (used for Open / New), clearing history."""
        self.page_width, self.page_height = other.page_width, other.page_height
        self.background = other.background
        self.background_image = other.background_image
        self.layers = other.layers
        self.active_index = other.active_index
        self.path = other.path
        self.undo_stack.clear()
        self._was_clean = True
        self.layers_changed.emit()
        self.changed.emit()
        self.modified_changed.emit(False)
