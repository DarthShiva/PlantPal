@echo off
setlocal
cd /d "%~dp0"
title PlantPal Weather + Smart Care FIXED
color 0A
cls
echo ========================================================
echo          PLANTPAL WEATHER + SMART CARE - FIXED
echo ========================================================
echo Folder: %CD%
echo.
echo Dashboard version: WEATHER + SMART CARE
echo Pages: Overview / Daily Tips / PlantPal Chat
echo Server: http://127.0.0.1:8002
echo.
if not exist "static\index.html" (
  echo ERROR: static\index.html is missing.
  echo Extract the entire ZIP before running this file.
  pause
  exit /b 1
)
where py >nul 2>nul
if %errorlevel%==0 (
  set "PY=py"
) else (
  where python >nul 2>nul
  if errorlevel 1 (
    echo Python was not found. Install Python 3.10+ from python.org
    echo and enable Add Python to PATH.
    pause
    exit /b 1
  )
  set "PY=python"
)
if not exist ".venv\Scripts\python.exe" (
  echo Creating Python environment...
  %PY% -m venv .venv
  if errorlevel 1 goto failed
)
echo Checking requirements...
".venv\Scripts\python.exe" -m pip install -r requirements.txt
if errorlevel 1 goto failed
echo.
echo Starting NEW PlantPal server on port 8002...
echo Keep this window open. Browser should open automatically.
".venv\Scripts\python.exe" main.py
goto end
:failed
echo.
echo Setup failed. Read the error above.
pause
:end
endlocal
