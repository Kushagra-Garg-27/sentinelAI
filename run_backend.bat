@echo off
title SentinelAI Backend Server
echo ========================================================
echo   Starting SentinelAI Backend (FastAPI + Uvicorn)
echo ========================================================
cd /d "%~dp0backend"

if exist "venv\Scripts\python.exe" (
    echo Using Python virtual environment: backend\venv
    echo Server starting on http://127.0.0.1:8000 ...
    echo API Docs available at http://127.0.0.1:8000/docs
    echo Press CTRL+C to stop.
    echo.
    venv\Scripts\python.exe -m uvicorn sentinel.main:app --host 127.0.0.1 --port 8000 --reload
) else (
    echo [ERROR] Python virtual environment not found in %~dp0backend\venv!
    echo Please ensure the venv is set up or install requirements.
    pause
)
