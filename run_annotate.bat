@echo off
chcp 65001 >nul
set PYTHONIOENCODING=utf-8
set PYTHONUTF8=1
cd /d "%~dp0"

rem Photo folder resolution (highest priority first):
rem   1) drag a folder onto this file
rem   2) run_annotate.bat "D:\my_photos" ["D:\my_labels"]
rem   3) default: the photos\ folder next to this file
rem Keep this file ASCII-only: cmd re-reads a .bat line by line, and UTF-8
rem text combined with a mid-file chcp corrupts the parsing. Chinese messages
rem are printed by scripts\annotate.py instead.
if not exist ".venv\Scripts\python.exe" (
    echo [ERROR] .venv not found - run scripts\setup_env.bat first.
    pause
    exit /b 1
)

set "SRC=%~1"
set "LBL=%~2"
if "%SRC%"=="" set "SRC=%~dp0photos"
if not exist "%SRC%" mkdir "%SRC%" 2>nul

echo ============================================
echo  Soybean pod annotator
echo  Photos : %SRC%
echo  Close this window to stop the server.
echo ============================================
echo.

if "%LBL%"=="" (
    ".venv\Scripts\python.exe" scripts\annotate.py --source "%SRC%"
) else (
    ".venv\Scripts\python.exe" scripts\annotate.py --source "%SRC%" --labels "%LBL%"
)

if errorlevel 1 (
    echo.
    echo [ERROR] annotator exited - see the message above.
    pause
)
exit /b 0
