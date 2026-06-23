@echo off
echo ===================================================
echo   SESAME Bluetooth History Server Bootstrapper
echo ===================================================
echo.
echo Preparing environment...

if not exist venv (
    echo [ERROR] Virtual environment 'venv' not found.
    echo Please run 'python -m venv venv' and install requirements.
    pause
    exit /b
)

echo Starting FastAPI Web Server on http://localhost:8000 ...
echo.

.\venv\Scripts\python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload

pause
