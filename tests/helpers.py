from PySide6.QtCore import QEvent, QPoint, QPointF, Qt
from PySide6.QtGui import QMouseEvent
from PySide6.QtTest import QTest
from PySide6.QtWidgets import QApplication

from creativeboard.core.document import Document
from creativeboard.state import ToolSettings
from creativeboard.ui.surface import DrawSurface


def make_surface(mode="canvas", w=900, h=700, doc=None):
    doc = doc or Document(800, 600)
    tools = ToolSettings()
    s = DrawSurface(doc, tools, mode)
    s.resize(w, h)
    s.show()
    if mode == "canvas":
        s.view.zoom = 1.0
        s.view.offset = QPointF(0, 0)
        s._fitted = True
    QTest.qWait(1)
    return s


def P(x, y):
    return QPoint(int(x), int(y))


def _send(s, etype, pos, button, buttons, mods):
    ev = QMouseEvent(etype, QPointF(pos[0], pos[1]), QPointF(s.mapToGlobal(P(*pos))), button,
                     buttons, mods)
    QApplication.sendEvent(s, ev)


def drag(s, pts, button=Qt.MouseButton.LeftButton, mods=Qt.KeyboardModifier.NoModifier, release=True):
    """Real mouse events carrying keyboard modifiers (QTest.mouseMove cannot)."""
    _send(s, QEvent.Type.MouseButtonPress, pts[0], button, button, mods)
    for xy in pts[1:]:
        _send(s, QEvent.Type.MouseMove, xy, Qt.MouseButton.NoButton, button, mods)
    if release:
        _send(s, QEvent.Type.MouseButtonRelease, pts[-1], button, Qt.MouseButton.NoButton, mods)


def line_pts(x0, y0, x1, y1, n=12):
    return [(x0 + (x1 - x0) * i / n, y0 + (y1 - y0) * i / n) for i in range(n + 1)]


def key(s, k, mods=Qt.KeyboardModifier.NoModifier):
    QTest.keyClick(s, k, mods)
