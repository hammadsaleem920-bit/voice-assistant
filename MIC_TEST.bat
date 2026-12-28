@echo off
cd /d "%~dp0"
if not exist ".venv\\Scripts\\python.exe" (
  echo Pehle START_ASSISTANT.bat ek dafa chala kar setup complete karein.
  pause
  exit /b 1
)
".venv\\Scripts\\python.exe" mic_test.py
echo.
pause
