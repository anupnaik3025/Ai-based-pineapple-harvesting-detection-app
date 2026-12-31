@echo off
cd /d "%~dp0\.."
echo Installing & starting PineHarvest Permanent Background Server...
.\venv\Scripts\python.exe server\manage_server.py install
start "" http://127.0.0.1:8000
pause
