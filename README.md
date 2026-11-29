# CreativeBoard

[![Windows CI](https://github.com/NsElgezawy/CreativeBoard/actions/workflows/build-windows.yml/badge.svg)](https://github.com/NsElgezawy/CreativeBoard/actions/workflows/build-windows.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

**A local-first screen annotation and drawing canvas for Windows.**

CreativeBoard is a lightweight desktop app for drawing over anything on your screen and for building
clean vector sketches in a standalone canvas. It is built with Python and PySide6/Qt 6, runs fully
offline, and does not require an account, telemetry, or cloud service.

![CreativeBoard overlay mode](docs/screenshots/overlay-mode.png)

*Overlay mode: annotate directly over the desktop with the floating toolbar.*

![CreativeBoard canvas mode](docs/screenshots/canvas-mode.png)

*Canvas mode: layers, vector objects, zoom/pan, and export to PNG, SVG, PDF, or JPEG.*

## Overview

CreativeBoard is designed for the moment when a screenshot is not enough. Use the transparent
overlay to explain an idea during a call, mark up a document, highlight part of a UI, or point at
something with a laser. Switch to Canvas mode when you need a proper workspace with layers,
selection, undo/redo, and high-quality exports.

The application is intentionally simple to run:

- **No installation required** for the prebuilt Windows executable.
- **No network access required** for normal use.
- **No accounts, analytics, or telemetry.**
- **No AI features** in version 1. Everything stays on your machine.

## Features

### Screen overlay

- Transparent, click-through overlay that works over any application.
- Pen, highlighter, eraser, line, arrow, rectangle, ellipse, triangle, diamond, text, and laser tools.
- Adjustable color, stroke width, opacity, fill mode, bold, and italic text.
- Whiteboard, blackboard, greenboard, and transparent backgrounds.
- Screenshot the full screen or a selected region, with annotations included.
- Capture a screen region directly into Canvas as an editable background.
- Descriptive tooltips with active hotkey shortcuts.
- Double-click the active tool to return to Interaction mode while keeping the tool selected.
- Save annotations as `.cbp` projects or export transparent PNGs.
- Send overlay annotations directly to Canvas mode for further editing.
- Move the overlay to the next monitor from the tray menu.
- Global hotkeys work even while the overlay is click-through.
- Floating toolbar with Mini, Expanded, and Collapsed modes; position is remembered.

### Canvas

- Standalone Paint-like workspace with a page and layers.
- Vector strokes, shapes, arrows, and text.
- Select, move, resize, rotate, nudge, duplicate, copy, cut, and paste objects.
- Layer visibility, locking, ordering, duplication, merging, and deletion.
- Unlimited undo/redo through a command stack.
- Zoom, pan, fit-to-window, grid, and canvas-size presets.
- Save projects as `.cbp`.
- Export to PNG (including transparent and high-DPI), SVG, PDF, and JPEG.

### Application behavior

- Single-instance guard: launching CreativeBoard again brings the existing window forward.
- Unsaved-canvas protection before replacing a modified Canvas document.
- Hotkey conflict notifications when a global shortcut is unavailable.
- Automatic recovery from unexpected UI errors so the overlay cannot trap the user.
- Restore the previous session on startup.
- Persistent settings in `%APPDATA%\CreativeBoard\settings.ini`.
- Rotating local log file for diagnostics.

## Installation

### Option 1: Run from source

Requirements:

- Windows 10 or Windows 11 (64-bit recommended)
- Python 3.10 or newer
- Git (optional, only for cloning)

```powershell
git clone https://github.com/NsElgezawy/CreativeBoard.git
cd CreativeBoard

python -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
python -m pip install -r requirements.txt
python run_creativeboard.py
```

Alternatively, double-click `run_from_source.bat`.

### Option 2: Build a standalone executable

```powershell
.\build_windows.bat
```

The script creates a virtual environment, installs dependencies, runs the full test suite, builds
`dist\CreativeBoard.exe` with PyInstaller, and smoke-tests the executable.

### Option 3: Use a release build

Download `CreativeBoard.exe` from the GitHub Releases page and run it. No Python installation is
required.

### Command line

```text
CreativeBoard.exe [--canvas] [--no-hotkeys] [--reset-settings] [--version]
```

| Option | Description |
|---|---|
| `--canvas` | Start directly in Canvas mode. |
| `--no-hotkeys` | Do not register global hotkeys. |
| `--reset-settings` | Clear saved settings before starting. |
| `--version` | Print the version and exit. |

## Usage

### Overlay mode

CreativeBoard starts in **Interaction mode**. The overlay is click-through, so your desktop behaves
normally while annotations remain visible.

1. Press **Ctrl+Alt+D**, click a drawing tool, or use the toolbar to enter **Drawing mode**.
2. Draw over any application.
3. Press **Esc**, **Ctrl+Alt+D**, or the pointer button to return to Interaction mode.
4. Double-click the active tool to return to Interaction mode while remembering that tool.

Use the **Screenshot to Canvas** button to capture a region and open it as an editable Canvas
background. The toolbar can be dragged anywhere on screen. Use its context menu to switch between
Mini, Expanded, and Collapsed modes, or press **Ctrl+Alt+T**.

### Canvas mode

Open Canvas from the toolbar, the tray menu, or by launching with `--canvas`.

- Choose a canvas size and background from **Canvas → Canvas size & background…**.
- Use the left rail to pick a tool.
- Manage layers from the right-hand panel.
- Save with **Ctrl+S** or export from the **File → Export** menu.
- Press **F1** for the in-app shortcut reference.

### Saving and restoring

- Overlay annotations can be saved as `.cbp` projects or exported as transparent PNGs.
- Canvas projects can be saved as `.cbp` and exported as PNG, SVG, PDF, or JPEG.
- The last session is autosaved on exit. Use **Save → Restore last session** to reopen it.
- Settings are stored per user, not inside the repository.

## Keyboard shortcuts

### Global hotkeys

| Shortcut | Action |
|---|---|
| `Ctrl+Alt+D` | Toggle Drawing ↔ Interaction mode |
| `Ctrl+Alt+Q` | Hide or show annotations |
| `Ctrl+Alt+C` | Clear annotations (undoable) |
| `Ctrl+Alt+S` | Screenshot with annotations |
| `Ctrl+Alt+Z` | Undo |
| `Ctrl+Alt+L` | Activate the laser pointer |
| `Ctrl+Alt+T` | Cycle toolbar Mini → Expanded → Collapsed |

Hotkeys can be overridden in `%APPDATA%\CreativeBoard\settings.ini` under `[hotkeys]`.

### Drawing tools

| Key | Tool |
|---|---|
| `V` | Select |
| `P` | Pen |
| `H` | Highlighter |
| `E` | Eraser |
| `L` | Line |
| `A` | Arrow |
| `R` | Rectangle |
| `O` | Ellipse |
| `U` | Triangle |
| `D` | Diamond |
| `T` | Text |
| `K` | Laser |
| `1` – `9` | Pick a palette color |

Hold **Shift** for straight lines, squares, circles, or 15° snapping. Hold **Alt** to draw shapes
from the center. Hold **Ctrl** with the eraser to erase whole objects.

### Canvas editing and view

| Shortcut | Action |
|---|---|
| `Ctrl+Z` / `Ctrl+Y` / `Ctrl+Shift+Z` | Undo / redo |
| `Ctrl+A` | Select all |
| `Ctrl+C` / `Ctrl+X` / `Ctrl+V` | Copy / cut / paste |
| `Ctrl+D` | Duplicate selection |
| `Delete` / `Backspace` | Delete selection |
| Arrow keys / `Shift` + arrows | Nudge 1 px / 10 px |
| `Ctrl+]` / `Ctrl+[` | Bring forward / send backward |
| `Ctrl+Shift+]` / `Ctrl+Shift+[` | Bring to front / send to back |
| `Ctrl+0` | Fit canvas to window |
| `Ctrl+1` | Actual size (100%) |
| `Ctrl++` / `Ctrl+-` | Zoom in / out |
| `Space` + drag or middle mouse | Pan |
| `F1` | Keyboard shortcut reference |

## Technology stack

| Area | Technology |
|---|---|
| Language | Python 3.10+ |
| UI toolkit | PySide6 / Qt 6 |
| Rendering | Qt painting, vector item model, SVG generation, PDF via `QPdfWriter` |
| Packaging | PyInstaller |
| Testing | pytest, Qt offscreen platform |
| Platform integration | Win32 APIs through `ctypes` for click-through, focus, and global hotkeys |
| CI | GitHub Actions on Windows |

## Project structure

```text
CreativeBoard/
├── .github/
│   └── workflows/
│       └── build-windows.yml      # Windows tests, build, smoke test, artifact upload
├── assets/                        # Application icon assets
├── creativeboard/
│   ├── core/                      # Document model, items, commands, rendering, SVG, file I/O
│   ├── platform/                  # Win32 integration with safe no-op fallbacks
│   ├── ui/                        # Overlay, canvas, toolbar, surface, tools, widgets, theme
│   ├── app.py                     # Application controller and entry point
│   ├── single_instance.py         # Local IPC guard for one running instance
│   └── state.py                   # Settings and tool state
├── docs/
│   └── screenshots/               # Real application screenshots
├── packaging/                     # PyInstaller spec and icon generation
├── tests/                         # Model, UI, IPC, export, performance, and smoke tests
├── build_windows.bat              # One-click Windows build
├── run_creativeboard.py           # Source/PyInstaller entry point
├── run_from_source.bat            # Convenience launcher
├── pyproject.toml                 # Package metadata and test configuration
├── requirements.txt               # Runtime dependency
├── requirements-dev.txt           # Test/build dependencies
├── CONTRIBUTING.md
├── CHANGELOG.md
└── LICENSE
```

### Design notes

- Every drawing element is a vector item in document coordinates, so SVG and PDF exports remain
  resolution-independent.
- Committed content is cached as a bitmap; only the active stroke is repainted while drawing.
- All document edits go through undoable commands.
- The overlay can always be released with **Esc**, the toolbar, the tray menu, or a global hotkey.
- The UI layer is kept separate from the pure document model.

## Testing

Install development dependencies:

```powershell
python -m pip install -r requirements-dev.txt
```

Run the suite:

```powershell
python -m pytest -q
```

The tests use Qt's `offscreen` platform, so they run without displaying windows. The suite covers
the document model, drawing tools, toolbar, overlay, canvas, file I/O, exports, single-instance IPC,
performance-sensitive paths, and application startup/shutdown.

Current local result:

```text
188 passed
```

## Building a release

```powershell
python packaging\make_icon.py
pyinstaller packaging\creativeboard.spec --noconfirm --clean
```

The executable is written to `dist\CreativeBoard.exe`.

## Roadmap

Roadmap items are directional and may change based on feedback.

- Improve multi-monitor workflows and per-monitor overlay behavior.
- Add richer text editing and typography controls.
- Expand shape and connector tools.
- Improve accessibility and keyboard-only navigation.
- Evaluate experimental Linux/macOS support while keeping Windows as the primary target.
- Add signed Windows release builds and automated release notes.

## Known limitations

- Version 1 covers one monitor at a time; use the tray menu to move the overlay.
- Screenshot backgrounds in Canvas are runtime-only and are not embedded in `.cbp` projects.
- Windows-specific behavior is implemented with Win32 calls. Automated tests run headless, so
  click-through and global-hotkey behavior should also be verified manually on Windows.
- The application is intentionally local-only in version 1.

## Contributing

Contributions are welcome. See [CONTRIBUTING.md](CONTRIBUTING.md) for setup, testing, and pull
request guidance. By participating, you agree to keep the project respectful and constructive.

## License

CreativeBoard is released under the [MIT License](LICENSE).

Copyright (c) 2026 CreativeBoard contributors.
