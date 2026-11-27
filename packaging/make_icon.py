"""Generate assets/creativeboard.ico + .png from the code-drawn app icon (run by the build)."""
import os
import struct
import sys

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from PySide6.QtCore import QBuffer, QByteArray, QIODevice
from PySide6.QtGui import QGuiApplication

from creativeboard.ui.appicon import render_app_icon

app = QGuiApplication.instance() or QGuiApplication([])
out = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets")
os.makedirs(out, exist_ok=True)
sizes = [16, 24, 32, 48, 64, 128, 256]
pngs = []
for s in sizes:
    ba = QByteArray()
    buf = QBuffer(ba)
    buf.open(QIODevice.OpenModeFlag.WriteOnly)
    render_app_icon(s).save(buf, "PNG")
    pngs.append(bytes(ba))
render_app_icon(256).save(os.path.join(out, "creativeboard.png"), "PNG")
# hand-built ICO container with embedded PNGs (works on Windows Vista+), no extra dependencies
header = struct.pack("<HHH", 0, 1, len(sizes))
offset = 6 + 16 * len(sizes)
entries, blobs = b"", b""
for s, data in zip(sizes, pngs):
    entries += struct.pack("<BBBBHHII", s % 256, s % 256, 0, 0, 1, 32, len(data), offset)
    blobs += data
    offset += len(data)
with open(os.path.join(out, "creativeboard.ico"), "wb") as f:
    f.write(header + entries + blobs)
print("wrote", os.path.join(out, "creativeboard.ico"))
