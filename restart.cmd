@echo off
powershell.exe -NoLogo -NoProfile -ExecutionPolicy Bypass -File "%~dp0scripts\beginner-web.ps1" restart %*
exit /b %errorlevel%
