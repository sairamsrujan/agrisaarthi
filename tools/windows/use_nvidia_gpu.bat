@echo off
rem Optional, only for a laptop with an NVIDIA graphics card: training then uses the card instead of the processor,
rem which is many times faster. It swaps torch for its CUDA 13.2 build of the same version (2.15.0), about 3 GB.
rem If the card cannot be used, it puts the normal build back. Run it once, before train_windows.bat.
call "%~dp0setup.bat"
if errorlevel 1 goto :end
if not exist "%UV%" goto :nouv

echo Installing the graphics-card build of torch, about 3 GB...
"%UV%" pip install --python "%PY%" --reinstall-package torch --reinstall-package torchvision torch==2.15.0+cu132 torchvision==0.29.2+cu132 --index-url https://download.pytorch.org/whl/cu132 --extra-index-url https://pypi.org/simple --index-strategy unsafe-best-match
if errorlevel 1 goto :back
"%PY%" -c "import torch; torch.ones(1).cuda(); print('Training will use the graphics card:', torch.cuda.get_device_name(0))"
if errorlevel 1 goto :back
goto :end

:back
echo.
echo The graphics card cannot be used (an old NVIDIA driver is the usual cause: update it and try again).
echo Putting the normal build back; training will use the processor.
"%UV%" pip install --python "%PY%" --reinstall-package torch --reinstall-package torchvision -r requirements-windows.txt
goto :end

:nouv
echo uv (tools\windows\uv.exe) is missing: start start_windows.bat once first, with internet.

:end
pause
