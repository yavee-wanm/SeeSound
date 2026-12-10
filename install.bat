@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Installing SeeSound dependencies...
py -m pip install --upgrade pip
py -m pip install -r requirements.txt
echo.
echo Installation finished. If there were errors, read README_TH.txt.
pause
