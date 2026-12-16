@echo off
rem Start AgriSaarthi on Windows: double-click this file.
rem The first start installs everything (about 15 minutes, needs internet); later starts take seconds.
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
  echo Installing AgriSaarthi for the first time...
  py -3.11 -m venv .venv || goto :nopython
  ".venv\Scripts\python.exe" -m pip install --upgrade pip
  ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :failed
)

if not exist "frontend\dist\index.html" (
  echo The web app is not built. Use the ready-to-run zip, or install Node.js and run:
  echo   cd frontend  then  npm install  then  npm run build
  pause
  exit /b 1
)

if not exist ".env" echo No .env file: the app works with ready-made advice. Copy your .env here for AI advice.

rem Open the browser once the server has had time to start
start "" cmd /c "timeout /t 20 /nobreak >nul & start http://localhost:8010"
".venv\Scripts\python.exe" -m agrisaarthi.app
pause
exit /b 0

:nopython
echo Python 3.11 is needed. Install it from https://www.python.org/downloads/release/python-3119/
echo and tick "Add python.exe to PATH" during the installation. Then double-click this file again.
pause
exit /b 1

:failed
echo Installing the Python packages failed. Check the internet connection, then double-click this file again.
rmdir /s /q .venv
pause
exit /b 1
