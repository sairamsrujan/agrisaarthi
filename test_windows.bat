@echo off
rem Run the automatic checks, the same as "pytest -q" on the Mac. A few minutes.
rem They need the photo downloads (the script says where to get them).
cd /d "%~dp0"
call tools\windows\setup.bat
if errorlevel 1 goto :end
call tools\windows\need_photos.bat
if errorlevel 1 goto :end
rem The checks search the knowledge base; the app builds it on its first start, so build it here if needed.
if not exist "data\chroma" "%PY%" -m agrisaarthi.rag
"%PY%" -m pytest -q

:end
pause
