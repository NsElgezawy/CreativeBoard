# Changelog

All notable changes to CreativeBoard are documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/), and this project
uses [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

## [Unreleased]

### Planned

- Improved multi-monitor overlay workflows.
- Richer text editing and typography controls.
- Additional shape and connector tools.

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
