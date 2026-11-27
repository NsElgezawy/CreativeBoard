"""Undo/redo infrastructure and the concrete document commands."""
from __future__ import annotations

import time
from contextlib import contextmanager
from typing import Callable


class Command:
    text = ""
    structural = False  # True when the layer list / page changes (UI must rebuild)
    merge_key = None    # commands with equal non-None keys may be merged

    def redo(self) -> None:
        raise NotImplementedError

    def undo(self) -> None:
        raise NotImplementedError

    def merge(self, other: "Command") -> bool:
        return False


class Composite(Command):
    def __init__(self, text: str, commands: list[Command] | None = None):
        self.text = text
        self.commands = commands or []
        self.structural = any(c.structural for c in self.commands)

    def add(self, cmd: Command) -> None:
        self.commands.append(cmd)
        self.structural = self.structural or cmd.structural

    def redo(self):
        for c in self.commands:
            c.redo()

    def undo(self):
        for c in reversed(self.commands):
            c.undo()


class UndoStack:
    """Linear undo history with clean-state tracking and macro grouping."""

    MERGE_WINDOW = 0.8  # seconds

    def __init__(self, limit: int = 500, on_change: Callable[[Command | None], None] | None = None):
        self.limit = limit
        self._undo: list[Command] = []
        self._redo: list[Command] = []
        self._clean = 0
        self._on_change = on_change
        self._macro: Composite | None = None
        self._last_push = 0.0

    # -- state ----------------------------------------------------------- #
    @property
    def can_undo(self) -> bool:
        return bool(self._undo)

    @property
    def can_redo(self) -> bool:
        return bool(self._redo)

    @property
    def undo_text(self) -> str:
        return self._undo[-1].text if self._undo else ""

    @property
    def redo_text(self) -> str:
        return self._redo[-1].text if self._redo else ""

    @property
    def is_clean(self) -> bool:
        return self._clean == len(self._undo)

    def set_clean(self) -> None:
        self._clean = len(self._undo)

    def clear(self) -> None:
        self._undo.clear()
        self._redo.clear()
        self._clean = 0

    def __len__(self) -> int:
        return len(self._undo)

    # -- operations ------------------------------------------------------ #
    def push(self, cmd: Command, applied: bool = False) -> None:
        """Execute *cmd* (unless *applied*) and record it."""
        if not applied:
            cmd.redo()
        if self._macro is not None:
            self._macro.add(cmd)
            return
        now = time.monotonic()
        if (self._undo and cmd.merge_key is not None and not self._redo
                and self._undo[-1].merge_key == cmd.merge_key
                and now - self._last_push < self.MERGE_WINDOW
                and self._clean != len(self._undo)
                and self._undo[-1].merge(cmd)):
            self._last_push = now
            self._notify(cmd)
            return
        self._last_push = now
        if self._redo:
            if self._clean > len(self._undo):
                self._clean = -1
            self._redo.clear()
        self._undo.append(cmd)
        if len(self._undo) > self.limit:
            drop = len(self._undo) - self.limit
            del self._undo[:drop]
            self._clean -= drop
        self._notify(cmd)

    def undo(self) -> bool:
        if not self._undo:
            return False
        cmd = self._undo.pop()
        cmd.undo()
        self._redo.append(cmd)
        self._notify(cmd)
        return True

    def redo(self) -> bool:
        if not self._redo:
            return False
        cmd = self._redo.pop()
        cmd.redo()
        self._undo.append(cmd)
        self._notify(cmd)
        return True

    @contextmanager
    def macro(self, text: str):
        """Group every command pushed inside the block into one undo step."""
        if self._macro is not None:  # nested: just join the outer macro
            yield
            return
        self._macro = Composite(text)
        try:
            yield
        finally:
            comp, self._macro = self._macro, None
            if comp.commands:
                self._undo_push_done(comp)

    def _undo_push_done(self, comp: Composite) -> None:
        if self._redo:
            if self._clean > len(self._undo):
                self._clean = -1
            self._redo.clear()
        self._undo.append(comp)
        self._last_push = 0.0
        self._notify(comp)

    def _notify(self, cmd) -> None:
        if self._on_change:
            self._on_change(cmd)


# --------------------------------------------------------------------------- #
# concrete commands
# --------------------------------------------------------------------------- #
class SetLayerItems(Command):
    """Replace a layer's item list (used for add/delete/erase/reorder/clear)."""

    def __init__(self, layer, before: list, after: list, text: str = "Edit"):
        self.layer, self.before, self.after, self.text = layer, list(before), list(after), text

    def redo(self):
        self.layer.items = list(self.after)

    def undo(self):
        self.layer.items = list(self.before)


class AddItems(Command):
    def __init__(self, layer, items: list, text: str = "Draw"):
        self.layer, self.items, self.text = layer, list(items), text

    def redo(self):
        self.layer.items.extend(self.items)

    def undo(self):
        ids = {id(i) for i in self.items}
        self.layer.items = [i for i in self.layer.items if id(i) not in ids]


class ChangeItems(Command):
    """Apply property/geometry snapshots to items (move, resize, restyle)."""

    def __init__(self, items: list, before: list[dict], after: list[dict], text: str = "Change"):
        self.items, self.before, self.after, self.text = list(items), before, after, text

    def redo(self):
        for it, st in zip(self.items, self.after):
            it.apply_state(st)

    def undo(self):
        for it, st in zip(self.items, self.before):
            it.apply_state(st)


class AddLayer(Command):
    structural = True

    def __init__(self, doc, layer, index: int, text: str = "Add layer"):
        self.doc, self.layer, self.index, self.text = doc, layer, index, text
        self._prev_active = doc.active_index

    def redo(self):
        self.doc.layers.insert(self.index, self.layer)
        self.doc.active_index = self.index

    def undo(self):
        self.doc.layers.remove(self.layer)
        self.doc.active_index = max(0, min(self._prev_active, len(self.doc.layers) - 1))


class RemoveLayer(Command):
    structural = True
    text = "Delete layer"

    def __init__(self, doc, layer):
        self.doc, self.layer = doc, layer
        self.index = doc.layers.index(layer)
        self._prev_active = doc.active_index

    def redo(self):
        self.doc.layers.remove(self.layer)
        self.doc.active_index = max(0, min(self.index, len(self.doc.layers) - 1))

    def undo(self):
        self.doc.layers.insert(self.index, self.layer)
        self.doc.active_index = self._prev_active


class MoveLayer(Command):
    structural = True
    text = "Reorder layer"

    def __init__(self, doc, src: int, dst: int):
        self.doc, self.src, self.dst = doc, src, dst

    def _move(self, a, b):
        layer = self.doc.layers.pop(a)
        self.doc.layers.insert(b, layer)
        self.doc.active_index = b

    def redo(self):
        self._move(self.src, self.dst)

    def undo(self):
        self._move(self.dst, self.src)


class LayerProps(Command):
    structural = True

    def __init__(self, layer, before: dict, after: dict, text: str = "Layer properties"):
        self.layer, self.before, self.after, self.text = layer, before, after, text
        self.merge_key = ("layer", id(layer), tuple(sorted(after))) if list(after) == ["opacity"] else None

    def _set(self, d):
        for k, v in d.items():
            setattr(self.layer, k, v)

    def redo(self):
        self._set(self.after)

    def undo(self):
        self._set(self.before)

    def merge(self, other):
        if isinstance(other, LayerProps) and other.layer is self.layer:
            self.after = dict(other.after)
            return True
        return False


class SetPage(Command):
    structural = True
    text = "Canvas size"

    def __init__(self, doc, before: tuple, after: tuple):
        self.doc, self.before, self.after = doc, before, after

    def _set(self, v):
        self.doc.page_width, self.doc.page_height, self.doc.background = v

    def redo(self):
        self._set(self.after)

    def undo(self):
        self._set(self.before)
