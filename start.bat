@echo off
cd /d "%~dp0"
echo === SocialGen setup ===

set PY=python
where python >nul 2>nul
if errorlevel 1 (
  where py >nul 2>nul
  if errorlevel 1 (
    echo ERROR: Python not found. Install Python 3.10+ from python.org and tick "Add python.exe to PATH".
    pause
    exit /b 1
  )
  set PY=py -3
)
where node >nul 2>nul
if errorlevel 1 (
  echo ERROR: Node.js not found. Install Node 20+ from nodejs.org, then run this again.
  pause
  exit /b 1
)

if not exist backend\.venv (
  echo Creating Python environment...
  %PY% -m venv backend\.venv
  if errorlevel 1 goto :fail
)
echo Installing backend dependencies...
backend\.venv\Scripts\python -m pip install -q -r backend\requirements.txt
if errorlevel 1 goto :fail

if not exist frontend\dist (
  echo Building frontend, this takes a few minutes the first time...
  pushd frontend
  call npm install --no-audit --no-fund
  if errorlevel 1 goto :fail
  call npx ng build
  if errorlevel 1 goto :fail
  popd
)

echo.
echo Starting server. Open http://localhost:8000 in your browser. Press Ctrl+C to stop.
cd backend
.venv\Scripts\python -m uvicorn app.main:app --host 127.0.0.1 --port 8000
pause
exit /b 0

:fail
echo.
echo Setup failed. Scroll up to read the error message.
pause
exit /b 1
