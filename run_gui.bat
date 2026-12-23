@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] .venv not found. Run scripts\setup_env.bat first.
    pause
    exit /b 1
)

echo ============================================
echo  Soybean Pod Counting GUI
echo  Keep this window open; close it to stop.
echo ============================================
echo.

".venv\Scripts\python.exe" app.py %*

if errorlevel 1 (
    echo.
    echo [ERROR] The GUI exited with an error - see the message above.
    pause
)
