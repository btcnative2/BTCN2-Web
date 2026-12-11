@echo off
cd /d "%~dp0"
py -3 -m PyInstaller --noconfirm --clean --onefile --name BTCN2-CPU-Worker lan_worker.py
if errorlevel 1 exit /b 1
echo Worker build: dist\BTCN2-CPU-Worker.exe
