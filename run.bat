@echo off
chcp 65001 >nul
cd /d "%~dp0"
py main.py
if errorlevel 1 (
  echo.
  echo Could not start SeeSound. Check Python installation and README_TH.txt.
  pause
)
