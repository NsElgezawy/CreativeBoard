# Contributing to CreativeBoard

Thanks for your interest in improving CreativeBoard. This project is a local-first Windows desktop
application built with Python and PySide6. Please keep changes focused, preserve existing behavior,
and include tests for functional changes.

## Before you start

- Use Python 3.10 or newer.
- Windows is the primary supported platform.
- Read the [README](README.md) for setup and usage.
- For larger changes, open an issue first so the approach can be discussed.

## Development setup

```powershell
git clone https://github.com/NsElgezawy/CreativeBoard.git
cd CreativeBoard

python -m venv .venv
.\.venv\Scripts\Activate.ps1

python -m pip install --upgrade pip
python -m pip install -r requirements-dev.txt
```

Run the application:

```powershell
python run_creativeboard.py
```

Run the test suite:

```powershell
python -m pytest -q
```

Tests use Qt's `offscreen` platform and should not require an interactive desktop.

## Coding guidelines

- Keep the document model in `creativeboard/core/` independent of widgets.
- Put user-interface behavior in `creativeboard/ui/` and platform integration in
  `creativeboard/platform/`.
- Route document edits through the existing undoable command stack.
- Preserve vector rendering so PNG, SVG, and PDF exports remain correct.
- Avoid new runtime dependencies unless they are clearly necessary.
- Do not add telemetry, accounts, or network requirements.
- Keep the overlay escape paths intact: `Esc`, the toolbar, the tray menu, and the global hotkey
  must always release the overlay.
- Match the existing code style and keep changes small and reviewable.

## Tests

Add or update tests for every behavior change. Before opening a pull request, run:

```powershell
python -m pytest -q
```

For Windows-specific behavior that cannot be covered headlessly, describe the manual verification
you performed.

## Pull requests

1. Fork the repository and create a focused branch.
2. Make the smallest change that solves the problem.
3. Add or update tests.
4. Update documentation if user-facing behavior changes.
5. Confirm the full test suite passes.
6. Open a pull request with a clear description of the problem, the approach, and the verification.

Please avoid unrelated refactors, mass formatting changes, or generated build artifacts in pull
requests.

## Commit messages

Use clear, imperative commit messages, for example:

```text
Fix single-instance notification handshake
Add canvas export regression test
Document Windows build steps
```

## Reporting bugs

Include:

- Windows version
- Python version, if running from source
- Steps to reproduce
- Expected and actual behavior
- Relevant lines from `%APPDATA%\CreativeBoard\creativeboard.log`

Do not include secrets, credentials, or private screenshots in issues.

## License

By contributing, you agree that your contributions are licensed under the project's MIT License.
