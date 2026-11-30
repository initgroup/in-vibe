@echo off
py -3.12 -B -X utf8 "%~dp0..\tools\service.py" restart
exit /b %errorlevel%
