@echo off
py -3.12 -B -X utf8 "%~dp0..\harness\verify_drill.py"
if not "%errorlevel%"=="0" exit /b %errorlevel%
py -3.12 -B -X utf8 "%~dp0..\harness\validate.py" --profile ci --verbose --record
exit /b %errorlevel%
