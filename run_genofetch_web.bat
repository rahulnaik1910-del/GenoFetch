@echo off
setlocal
set "APP_DIR=%~dp0"
set "VENV_PY=%APP_DIR%.venv\Scripts\python.exe"

if not exist "%VENV_PY%" (
    echo [ERROR] Virtual environment not found at: "%VENV_PY%"
    pause
    exit /b 1
)

echo Starting GenoFetch v2.1 Web Portal...
"%VENV_PY%" -m streamlit run "%APP_DIR%app_v2_1.py"
pause
