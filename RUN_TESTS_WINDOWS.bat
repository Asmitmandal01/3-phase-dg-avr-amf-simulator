@echo off
title 3-Phase DG Simulator - Automated Tests
cd /d "%~dp0"

echo ========================================================
echo   Running 31 Automated Tests ^(including 12 AMF Faults^)
echo ========================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python is not installed yet, or "Add python.exe to PATH" was not ticked.
    echo Install Python from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
    pause
    exit /b 1
)

if not exist ".venv\Scripts\pytest.exe" (
    echo First-time setup: creating local environment and installing packages...
    python -m venv .venv
    ".venv\Scripts\pip.exe" install -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Setup failed. Check internet connection and try again.
        pause
        exit /b 1
    )
)

set PYTHONPATH=.
".venv\Scripts\pytest.exe" -v
echo.
echo Done! If you see "31 passed", every safety check succeeded.
pause
