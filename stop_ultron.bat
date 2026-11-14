@echo off
title ULTRON Safe Shutdown
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" (
    ".venv\Scripts\python.exe" scripts\stop_ultron.py
) else (
    python scripts\stop_ultron.py
)
if %ERRORLEVEL% NEQ 0 (
    echo [!] Shutdown reported an error. Review the output above.
    pause
)
