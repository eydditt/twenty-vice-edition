@echo off
powershell.exe -NoLogo -NoProfile -ExecutionPolicy RemoteSigned -File "%~dp0start-local.ps1"
exit /b %ERRORLEVEL%
