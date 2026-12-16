@echo off
REM ==========================================================================
REM  RecoverIQ - one-click launcher (Windows)
REM  Double-click to start the server and open the workbench in your browser.
REM  Optional: run_recoveriq.bat 8090   (use a different port; default 8080)
REM ==========================================================================
setlocal
cd /d "%~dp0"
title RecoverIQ Server

set "PORT=8080"
if not "%~1"=="" set "PORT=%~1"
set "URL=http://localhost:%PORT%/"
set "PY=venv\Scripts\python.exe"

REM --- 1. Already running? Just open the browser --------------------------
netstat -ano | findstr /r /c:":%PORT% .*LISTENING" >nul
if not errorlevel 1 (
    echo RecoverIQ already appears to be running on port %PORT%. Opening %URL%
    start "" "%URL%"
    exit /b 0
)

REM --- 2. Python virtual environment --------------------------------------
if not exist "%PY%" (
    echo [1/3] Creating Python virtual environment in .\venv ...
    py -3 -m venv venv >nul 2>&1
    if not exist "%PY%" python -m venv venv
    if not exist "%PY%" (
        echo.
        echo ERROR: Could not create a virtual environment.
        echo Install Python 3.10+ from https://www.python.org/downloads/ and tick "Add python.exe to PATH".
        pause
        exit /b 1
    )
)

REM --- 3. Dependencies (re-installed only when requirements.txt changes) ---
fc /b requirements.txt venv\.requirements.installed >nul 2>&1
if errorlevel 1 (
    echo [2/3] Installing Python packages from requirements.txt ...
    "%PY%" -m pip install --disable-pip-version-check -q -r requirements.txt
    if errorlevel 1 (
        echo.
        echo ERROR: Package installation failed. Check your internet connection and try again.
        pause
        exit /b 1
    )
    copy /y requirements.txt venv\.requirements.installed >nul
)

REM --- 4. Groq API key ----------------------------------------------------
if not exist ".env" (
    echo.
    echo WARNING: .env file not found, so GROQ_API_KEY is not set.
    echo          Contracts will be analysed with the regex rules only ^(no LLM^).
    echo          Create .env containing:  GROQ_API_KEY=your_key_here
    echo.
)

REM --- 5. Open the browser once the server answers, then run the server ---
start "" /min powershell -NoProfile -WindowStyle Hidden -Command "for ($i = 0; $i -lt 60; $i++) { try { Invoke-WebRequest -UseBasicParsing -TimeoutSec 1 '%URL%' | Out-Null; Start-Process '%URL%'; break } catch { Start-Sleep -Milliseconds 500 } }"

echo [3/3] Starting RecoverIQ at %URL%
echo       Keep this window open while you use the app. Close it or press Ctrl+C to stop.
echo.
"%PY%" server.py %PORT%

echo.
echo RecoverIQ server stopped.
pause
