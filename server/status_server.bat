@echo off
cd /d "%~dp0\.."
.\venv\Scripts\python.exe server\manage_server.py status
pause
