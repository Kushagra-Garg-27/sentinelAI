@echo off
title SentinelAI Frontend Dashboard
echo ========================================================
echo   Starting SentinelAI Frontend (React + Vite)
echo ========================================================
cd /d "%~dp0frontend"

echo Starting Vite dev server on http://127.0.0.1:5173 ...
echo Press CTRL+C to stop.
echo.
npm run dev -- --host 127.0.0.1 --port 5173
