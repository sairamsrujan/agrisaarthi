@echo off
rem The checks, the measurements and the training need the photos and the full-precision model. They are not in git
rem (2.9 GB): they are two downloads on the repository's Releases page. Ends with errorlevel 1 if a part is missing.
if exist "data\download_part_1_of_2.txt" if exist "data\download_part_2_of_2.txt" exit /b 0
echo.
echo This needs the photos, which are two separate downloads (about 3 GB in all). Signed in to GitHub, open
echo   https://github.com/sairamsrujan/agrisaarthi/releases/tag/data-v1
echo and download agrisaarthi_data_1.tar and agrisaarthi_data_2.tar. Leave them in Downloads (or put them in
echo this folder), then start this again: it unpacks them by itself.
exit /b 1
