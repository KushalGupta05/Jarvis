@echo off
setlocal
cd /d "%~dp0"
if not exist "venv\Scripts\python.exe" (
    python -m venv venv
    if errorlevel 1 goto :failed
)
set "requirements=requirements-voice.txt"
if /i "%~1"=="--light" set "requirements=requirements.txt"
"venv\Scripts\python.exe" -m pip install -r "%requirements%"
if errorlevel 1 goto :failed
if /i not "%~1"=="--light" (
    "venv\Scripts\python.exe" setup_models.py
    if errorlevel 1 goto :failed
)
echo Ready. Run run_jarvis.bat for the panel or run_text.bat for the console.
exit /b 0

:failed
echo Setup failed. Check Python 3.11 or newer and your internet connection.
echo For a smaller installation without dictation, try setup.bat --light.
pause
exit /b 1
