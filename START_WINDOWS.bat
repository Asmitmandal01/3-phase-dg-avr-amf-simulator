@echo off
title 3-Phase DG Simulator
cd /d "%~dp0"

echo ========================================================
echo   3-Phase DG Sizing, AVR ^& AMF Switchgear Simulator
echo ========================================================
echo.

where python >nul 2>nul
if errorlevel 1 (
    echo [ERROR] Python is not installed yet, or "Add python.exe to PATH" was not ticked.
    echo.
    echo Please install Python from https://www.python.org/downloads/
    echo IMPORTANT: On the first installer screen, TICK "Add python.exe to PATH".
    echo Then close this window and double-click START_WINDOWS.bat again.
    echo.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\uvicorn.exe" (
    echo First-time setup: creating local environment ^(takes ~30-60 seconds^)...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] Could not create Python environment.
        pause
        exit /b 1
    )
    echo Installing required free packages ^(needs internet this first time only^)...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip -q
    ".venv\Scripts\pip.exe" install -r requirements.txt
    if errorlevel 1 (
        echo [ERROR] Package install failed. Check your internet connection and try again.
        pause
        exit /b 1
    )
)

echo.
echo Starting simulator... Your web browser will open automatically in 3 seconds.
echo Keep this black window OPEN while using the app.
echo To stop the simulator later, close this window ^(or press Ctrl + C^).
echo.
start "" /b cmd /c "timeout /t 3 /nobreak >nul & start http://127.0.0.1:8000"
".venv\Scripts\uvicorn.exe" backend.main:app --host 127.0.0.1 --port 8000
pause
