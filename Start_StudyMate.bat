@echo off
setlocal
cd /d "%~dp0"
title StudyMate
py -3.12 --version >nul 2>&1
if not errorlevel 1 (
  py -3.12 main.py
  goto finish
)
py -3 --version >nul 2>&1
if not errorlevel 1 (
  py -3 main.py
  goto finish
)
python --version >nul 2>&1
if not errorlevel 1 (
  python main.py
  goto finish
)
echo Install Python 3.12 from https://www.python.org/downloads/windows/ and run this file again.
:finish
pause
