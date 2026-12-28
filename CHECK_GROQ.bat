@echo off
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  echo Pehle RUN_ASSISTANT.bat chala kar setup complete karein.
  pause
  exit /b 1
)
".venv\Scripts\python.exe" check_groq.py
pause
