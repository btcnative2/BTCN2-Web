@echo off
cd /d "%~dp0"
if exist "BTCN2-Web.exe" (
  "BTCN2-Web.exe" %*
) else (
  py -3 launcher.py %*
)
if errorlevel 1 pause
