@echo off
cd /d "%~dp0"
echo Starting PineHarvest Permanent Server...
.\venv\Scripts\python.exe server\manage_server.py start
start "" http://127.0.0.1:8000
