@echo off
setlocal
cd /d "%~dp0"
if not exist "venv\Scripts\pythonw.exe" (
    call setup.bat
    if errorlevel 1 exit /b 1
)
start "Jarvis" "venv\Scripts\pythonw.exe" main.py
