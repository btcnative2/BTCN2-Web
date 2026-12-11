@echo off
cd /d "%~dp0"
echo BTCN2 Web - Local Mining Ready
if exist "BTCN2-Web.exe" (
  "BTCN2-Web.exe" %*
) else if exist "launcher.py" (
  py -3 launcher.py %*
) else (
  echo Web launcher missing.
  exit /b 1
)
if errorlevel 1 pause
