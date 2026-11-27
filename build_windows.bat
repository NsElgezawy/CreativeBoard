@echo off
REM ============================================================
REM  CreativeBoard - one-click Windows build
REM  Requires Python 3.10+ (64-bit) on PATH.   Output: dist\CreativeBoard.exe
REM ============================================================
setlocal
cd /d "%~dp0"

echo [1/5] Creating virtual environment...
if not exist .venv ( python -m venv .venv || goto :fail )
call .venv\Scripts\activate.bat

echo [2/5] Installing dependencies...
python -m pip install --upgrade pip >nul
pip install -r requirements-dev.txt || goto :fail

echo [3/5] Running tests...
set QT_QPA_PLATFORM=offscreen
python -m pytest -q || goto :fail
set QT_QPA_PLATFORM=

echo [4/5] Generating icon and building executable...
python packaging\make_icon.py || goto :fail
pyinstaller packaging\creativeboard.spec --noconfirm --clean || goto :fail

echo [5/5] Smoke-testing the executable...
set CB_QUIT_AFTER_MS=2500
dist\CreativeBoard.exe --no-hotkeys
if errorlevel 1 goto :fail
set CB_QUIT_AFTER_MS=

echo.
echo SUCCESS:  dist\CreativeBoard.exe
exit /b 0

:fail
echo.
echo BUILD FAILED - see messages above.
exit /b 1
