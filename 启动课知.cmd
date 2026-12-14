@echo off
cd /d "%~dp0"
if not exist .venv\Scripts\python.exe (
  echo See README.md for first-time setup.
  pause
  exit /b 1
)
.venv\Scripts\python.exe -X utf8 scripts\start.py
if errorlevel 1 pause
