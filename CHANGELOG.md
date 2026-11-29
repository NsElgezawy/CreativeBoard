# Changelog

All notable changes to CreativeBoard are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Planned

- Improved multi-monitor overlay workflows.
- Richer text editing and typography controls.
- Additional shape and connector tools.

## [1.1.0] - 2026-11-29

### Added

- Region-to-Canvas capture: select part of the screen and open it directly as an editable Canvas background.
- Descriptive tooltips with active global hotkey shortcuts.
- Double-click the active drawing tool to return to Interaction mode while remembering the tool.
- Unsaved-canvas protection before replacing the document with overlay annotations or a screenshot.
- Hotkey conflict notification when a shortcut cannot be registered.
- Overlay hotkey guards so clear, undo, visibility, laser, and mode toggles do not affect the hidden overlay while Canvas is open.

### Changed

- Save menu positioning and file dialog parenting now account for the active mode and screen bounds.
- Autosave skips writes when the overlay document has no unsaved changes.
- Settings reset now uses the public `AppSettings.reset()` method.

### Fixed

- Double-clicking a tool no longer causes the next click on that button to be ignored.
- Canvas background images now render in the window, PNG/JPEG exports, and PDF exports.

## [1.0.0] - 2026-11-28

### Added

- Transparent screen overlay with pen, highlighter, eraser, shapes, arrows, text, and laser tools.
- Click-through Interaction mode and global Windows hotkeys.
- Floating toolbar with Mini, Expanded, and Collapsed modes.
- Screenshot capture for the full screen or a selected region.
- Canvas mode with layers, selection, zoom/pan, undo/redo, and page presets.
- Project save/open support using the `.cbp` format.
- PNG, SVG, PDF, and JPEG export.
- Session autosave and restore.
- Single-instance guard with second-launch notification.
- Windows build script, PyInstaller packaging, and GitHub Actions CI.

### Fixed

- Reliable single-instance IPC by keeping the client socket alive until the primary acknowledges.
- Newline-framed IPC messages with support for fragmented payloads.
- Buffered second-launch notifications that arrive while the application is still starting.
- In-progress text is committed before autosave and shutdown.
- Canvas close no longer prompts for saving twice after the user already discarded changes.
- Checkerboard and grid painting are limited to the visible viewport for better performance.
- Malformed project files now raise a user-facing project error instead of leaking low-level errors.
