@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (echo Run setup.bat first. & exit /b 1)
if not exist "frontend\node_modules\vite" (echo Run setup.bat first. & exit /b 1)
start "AeroSense API" cmd /k .venv\Scripts\python.exe -m uvicorn backend.app.main:app --host 127.0.0.1 --port 8000
start "AeroSense dashboard" cmd /k npm --prefix frontend run dev
echo Dashboard http://localhost:5173
echo Swagger http://localhost:8000/docs
