# -*- mode: python ; coding: utf-8 -*-
# Build:  pyinstaller packaging/creativeboard.spec --noconfirm
import os
import sys

ROOT = os.path.abspath(os.path.join(SPECPATH, ".."))
ICON = os.path.join(ROOT, "assets", "creativeboard.ico")

a = Analysis(
    [os.path.join(ROOT, "run_creativeboard.py")],
    pathex=[ROOT],
    datas=[(os.path.join(ROOT, "assets", "creativeboard.png"), "assets")],
    hiddenimports=["PySide6.QtNetwork"],
    excludes=["tkinter", "unittest", "pydoc", "test", "pytest", "PySide6.QtQml", "PySide6.QtQuick",
              "PySide6.QtOpenGL", "PySide6.QtSql", "PySide6.QtTest", "PySide6.QtPdf", "PySide6.QtSvg"],
    noarchive=False,
)
pyz = PYZ(a.pure)
exe = EXE(
    pyz, a.scripts, a.binaries, a.datas, [],
    name="CreativeBoard",
    console=False,                       # windowed app, no console flash
    icon=ICON if os.path.exists(ICON) else None,
    upx=False,
    disable_windowed_traceback=False,
    runtime_tmpdir=None,
)
