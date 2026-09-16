@echo off
title SentinelAI Suite Launcher
echo ========================================================
echo   Launching SentinelAI Intelligence Platform Suite
echo ========================================================
echo.
echo 1. Launching Backend Server in new window...
start "SentinelAI Backend" "%~dp0run_backend.bat"

echo 2. Waiting 2 seconds for backend initialization...
timeout /t 2 /nobreak >nul

echo 3. Launching Frontend Dashboard in new window...
start "SentinelAI Frontend" "%~dp0run_frontend.bat"

echo.
echo ========================================================
echo   Services are running!
echo   - Backend API and Docs: http://127.0.0.1:8000/docs
echo   - Frontend Dashboard: http://127.0.0.1:5173
echo ========================================================
timeout /t 5
