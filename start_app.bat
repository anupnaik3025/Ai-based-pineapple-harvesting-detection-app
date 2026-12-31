@echo off
cd /d "%~dp0"
echo Starting AnanasAI - Pineapple Harvest Readiness Detector...
start "" http://127.0.0.1:8000
.\venv\Scripts\python.exe -m uvicorn backend.app:app --host 127.0.0.1 --port 8000
pause
