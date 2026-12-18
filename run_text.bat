@echo off
setlocal
cd /d "%~dp0"
if not exist "venv\Scripts\python.exe" (
    call setup.bat --light
    if errorlevel 1 exit /b 1
)
"venv\Scripts\python.exe" text_main.py
