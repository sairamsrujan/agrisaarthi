@echo off
rem Measure the trained model again on the test photos, as on the Mac:
rem   python -m agrisaarthi.evaluate models/runs/convnext_tiny.pt   then   python -m agrisaarthi.evaluate compare
rem   evaluate_windows.bat                                   the full-precision ConvNeXt-Tiny from the Mac
rem   evaluate_windows.bat models\runs\efficientnet_b3.pt    another trained model
rem About 30-60 minutes on a laptop processor. Results go to reports\convnext_tiny\ and the app's Model report page.
rem Needs the photo downloads (the script says where to get them).
cd /d "%~dp0"
call tools\windows\setup.bat
if errorlevel 1 goto :end
call tools\windows\need_photos.bat
if errorlevel 1 goto :end
set "MODEL=%~1"
if "%MODEL%"=="" set "MODEL=models\runs\convnext_tiny.pt"
"%PY%" -m agrisaarthi.evaluate "%MODEL%"
if errorlevel 1 goto :end
"%PY%" -m agrisaarthi.evaluate compare

:end
pause
