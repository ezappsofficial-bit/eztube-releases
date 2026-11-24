@echo off
cd /d "%~dp0"
powershell -ExecutionPolicy Bypass -File ".\deploy-site.ps1"
echo.
pause