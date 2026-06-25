@echo off
REM ============================================================
REM  CW Panel Modeler - offline install
REM  Requires: Windows x64 + Python 3.12 (with tkinter, from python.org)
REM  Creates a local venv and installs all deps from the bundled wheels.
REM ============================================================
setlocal
cd /d "%~dp0"

where python >nul 2>nul
if errorlevel 1 (
  echo [ERROR] Python not found on PATH. Install Python 3.12 (64-bit) from
  echo         https://www.python.org/downloads/  ^(check "Add python.exe to PATH"^), then re-run.
  pause
  exit /b 1
)

echo Creating virtual environment (venv)...
python -m venv venv
if errorlevel 1 ( echo [ERROR] venv creation failed. & pause & exit /b 1 )

echo Installing dependencies from bundled wheels (offline)...
venv\Scripts\python -m pip install --upgrade pip --no-index --find-links=wheels >nul 2>nul
venv\Scripts\python -m pip install --no-index --find-links=wheels -r requirements.txt
if errorlevel 1 (
  echo [ERROR] Install failed. The bundled wheels are for Windows x64 / Python 3.12.
  echo         Make sure this machine matches, or run online: venv\Scripts\pip install -r requirements.txt
  pause
  exit /b 1
)

echo.
echo Done. Launch with  run.bat  (or: venv\Scripts\python app\app.py)
pause
