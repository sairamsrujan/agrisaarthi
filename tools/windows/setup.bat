@echo off
rem First-time setup, shared by start_windows.bat, test_windows.bat, evaluate_windows.bat and train_windows.bat.
rem   1. Makes .env (your API keys) from .env.example, once, and opens it in Notepad.
rem   2. Unpacks the photo downloads (agrisaarthi_data_*.tar), found in this folder or in Downloads, once.
rem   3. Gets uv (tools\windows\get_uv.ps1), which installs Python 3.11 and the exact package versions of the Mac
rem      (requirements-windows.txt) into .venv, once. Nothing has to be installed first.
rem Afterwards PY is the Python to use. Ends with errorlevel 1 if something failed.
cd /d "%~dp0..\.."
set "PYTHONUTF8=1"
set "HF_HUB_DISABLE_SYMLINKS_WARNING=1"
set "PY=%CD%\.venv\Scripts\python.exe"
set "UV=%CD%\tools\windows\uv.exe"

rem Windows refuses file paths over 260 characters, and the deepest files here add about 150 to this folder's path.
if "%CD:~90,1%"=="" goto :keys
echo WARNING: this folder is deep inside other folders, so some file names may become too long for Windows.
echo If something fails, move the AgriSaarthi folder to C:\ and start again.
echo.

:keys
if exist ".env" goto :photos
copy ".env.example" ".env" >nul
echo Made the file .env for your own API keys and opened it in Notepad.
echo Paste each key after its "=" sign and save. Without keys the app still works, with ready-made advice.
echo.
start "" notepad ".env"

:photos
set "TARFAILED="
for %%f in ("agrisaarthi_data_*.tar" "%USERPROFILE%\Downloads\agrisaarthi_data_*.tar") do call :unpack "%%~ff"
if defined TARFAILED exit /b 1

:python
if exist ".venv\agrisaarthi_ready.txt" exit /b 0
echo Installing AgriSaarthi for the first time: Python 3.11 and its packages, about 2 GB.
echo This needs internet and takes 10-30 minutes. Later starts take seconds.
echo.
if exist ".venv" rmdir /s /q .venv
if exist "%UV%" goto :install
echo Getting uv, the tool that installs Python...
powershell -NoProfile -ExecutionPolicy Bypass -File "%CD%\tools\windows\get_uv.ps1"
if not exist "%UV%" goto :failed

:install
"%UV%" venv --python 3.11 .venv
if errorlevel 1 goto :failed
"%UV%" pip install --python "%PY%" -r requirements-windows.txt
if errorlevel 1 goto :failed
echo installed > ".venv\agrisaarthi_ready.txt"
echo.
echo Installed.
exit /b 0

:failed
echo.
echo Installing failed. Check the internet connection, then start again.
if exist ".venv" rmdir /s /q .venv
exit /b 1

rem ---- unpack one photo download into this folder, then delete the download
:unpack
echo Unpacking %~nx1, about 5 minutes...
"%SystemRoot%\System32\tar.exe" -xf "%~1"
if errorlevel 1 goto :unpackfailed
del "%~1"
echo Unpacked; the downloaded file was deleted, it is no longer needed.
echo.
goto :eof

:unpackfailed
echo Unpacking %~nx1 failed. Check that the disk has at least 10 GB free, then start again.
set "TARFAILED=1"
goto :eof
