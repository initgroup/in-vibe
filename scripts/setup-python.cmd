@echo off
py -3.12 -c "import sys" >nul 2>&1
if errorlevel 1 (
    echo Python 3.12 with the Windows Python Launcher is required.
    echo Install it from https://www.python.org/downloads/windows/ and run this command again.
    exit /b 2
)
py -3.12 -B -X utf8 "%~dp0..\tools\service.py" setup
exit /b %errorlevel%
