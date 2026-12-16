@echo off
rem Train the main model again, exactly as "bash tools/train_on_mac.sh convnext_tiny" does on the Mac:
rem the same photos, settings and budget (config.yaml: 12 epochs of 24,000 photos), then the same measurements.
rem   train_windows.bat                     ConvNeXt-Tiny, the main model
rem   train_windows.bat efficientnet_b3     another model (also dinov2_small or mobilenet_v3_large)
rem On a laptop processor this is slow, probably 2-3 days. With an NVIDIA graphics card,
rem run tools\windows\use_nvidia_gpu.bat once first (a few hours instead).
rem Safe to stop (close the window) and start again: it continues after the last finished epoch.
rem Keep the laptop plugged in, and set Sleep to Never in Settings while it trains.
rem The new model replaces models\runs\convnext_tiny.pt. The app keeps using models\convnext_tiny.pt until you run:
rem   .venv\Scripts\python -m agrisaarthi.model publish models\runs\convnext_tiny.pt models\convnext_tiny.pt
rem Needs the photo downloads (the script says where to get them).
cd /d "%~dp0"
call tools\windows\setup.bat
if errorlevel 1 goto :end
call tools\windows\need_photos.bat
if errorlevel 1 goto :end
set "ARCH=%~1"
if "%ARCH%"=="" set "ARCH=convnext_tiny"
"%PY%" -u -m agrisaarthi.train --arch %ARCH% --out models\runs --resume
if errorlevel 1 goto :end
"%PY%" -m agrisaarthi.evaluate models\runs\%ARCH%.pt
if errorlevel 1 goto :end
"%PY%" -m agrisaarthi.evaluate compare

:end
pause
