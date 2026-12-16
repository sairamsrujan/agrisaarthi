@echo off
rem Start AgriSaarthi on Windows: double-click this file.
rem The first start installs everything (needs internet, 10-30 minutes); later starts take seconds.
rem It works without the photo downloads; only testing, measuring and training need them.
cd /d "%~dp0"
call tools\windows\setup.bat
if errorlevel 1 goto :end

if exist "frontend\dist\index.html" goto :keys
echo The built web app (frontend\dist) is missing. Get it again with: git pull   or install Node.js and run:
echo   cd frontend  then  npm install  then  npm run build
goto :end

:keys
echo.
echo Starting AgriSaarthi. The browser opens http://localhost:8010 in about 20 seconds.
echo If it cannot connect yet, wait a little and press F5. To stop AgriSaarthi, close this window.
echo.
rem Open the browser once the server has had time to start
start "" cmd /c "timeout /t 20 /nobreak >nul & start http://localhost:8010"
"%PY%" -m agrisaarthi.app

:end
pause
