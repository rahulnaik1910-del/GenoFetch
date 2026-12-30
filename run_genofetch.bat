@echo off
setlocal
set "APP_DIR=%~dp0"
set "VENV_PY=%APP_DIR%.venv\Scripts\python.exe"

if not exist "%VENV_PY%" (
    echo [ERROR] Virtual environment not found at: "%VENV_PY%"
    echo Please create or restore .venv inside "%APP_DIR%".
    pause
    exit /b 1
)

if "%~1"=="" (
    echo ===== GenoFetch v2.1 Portable Launcher =====
    echo Running: genofetch --help
    echo.
    "%VENV_PY%" -m genofetch_cli_v21_visualization --help
    echo.
    echo Tip: Pass any GenoFetch command directly, e.g.:
    echo   run_genofetch.bat seq demo-fasta chr1 1 100
    echo   run_genofetch.bat ann demo-genome chr1 1 100
    echo.
    pause
    exit /b %ERRORLEVEL%
)

"%VENV_PY%" -m genofetch_cli_v21_visualization %*
exit /b %ERRORLEVEL%
