@echo off
cd /d "%~dp0"
py -3 tools/prepare_build.py
if errorlevel 1 exit /b 1
py -3 -m PyInstaller --noconfirm --clean --onedir --name BTCN2-Web --add-data "public;public" --add-data "version.json;." --add-data "publisher-key.json;." --add-data "lan_worker.py;." --add-data "cpu_v3.py;." --add-data "parallel_sha.py;." launcher.py
if errorlevel 1 exit /b 1
echo Build complete: dist\BTCN2-Web\BTCN2-Web.exe
