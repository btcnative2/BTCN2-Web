@echo off
cd /d "%~dp0"
if "%~1"=="" (
 echo Drag your assigned worker JSON onto this file, or pass its path.
 pause
 exit /b 1
)
if exist "BTCN2-CPU-Worker.exe" (
 "BTCN2-CPU-Worker.exe" %*
) else (
 py -3 lan_worker.py %*
)
pause
