@echo off
title ULTRON Local Launcher
cd /d "%~dp0"

echo ================================================================================
echo   ULTRON - local API and web interface
echo ================================================================================
echo.

where python >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Python was not found in PATH. Install Python 3.10 or newer.
    pause
    exit /b 1
)

python -c "import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)" >nul 2>nul
if %ERRORLEVEL% NEQ 0 (
    echo [ERROR] Python 3.10 or newer is required.
    pause
    exit /b 1
)

if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" scripts\start_ultron.py
) else (
    python scripts\start_ultron.py
)
if %ERRORLEVEL% NEQ 0 (
    echo.
    echo [!] ULTRON startup failed. Review the diagnostic output above.
    pause
)
