@echo off
setlocal
cd /d "%~dp0"
title JARVIS AI Assistant

set "PYTHON="
py -3.11 --version >nul 2>nul
if not errorlevel 1 set "PYTHON=py -3.11"
if not defined PYTHON (
    py -3.12 --version >nul 2>nul
    if not errorlevel 1 set "PYTHON=py -3.12"
)
if not defined PYTHON (
    echo ERROR: Python 3.11 ya 3.12 install karein aur Add Python to PATH select karein.
    pause
    exit /b 1
)

if not exist ".venv\Scripts\python.exe" (
    echo [1/3] Python environment create ho raha hai...
    %PYTHON% -m venv .venv
    if errorlevel 1 goto setup_error
)

if not exist ".venv\.packages_ready" (
    echo [2/3] Pehli dafa packages install ho rahe hain. Internet on rakhein...
    ".venv\Scripts\python.exe" -m pip install --upgrade pip
    if errorlevel 1 goto setup_error
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt
    if errorlevel 1 goto setup_error
    echo ready> ".venv\.packages_ready"
)

if not exist ".env" (
    copy ".env.example" ".env" >nul
    echo .env file ban gayi hai. Groq API key paste karke save karein.
    notepad ".env"
    echo Save karne ke baad START_ASSISTANT.bat dobara double-click karein.
    pause
    exit /b 0
)

echo [3/3] Assistant start ho raha hai...
".venv\Scripts\python.exe" main.py
if errorlevel 1 (
    echo.
    echo Error aya. Upar console mein details dekhein.
    pause
)
exit /b 0

:setup_error
echo.
echo Setup fail hua. Internet aur Python installation check karein.
pause
exit /b 1
