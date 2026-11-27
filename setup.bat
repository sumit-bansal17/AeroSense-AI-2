@echo off
setlocal
cd /d "%~dp0"
where python >nul 2>&1 || (echo Install Python 3.11 or newer. & exit /b 1)
where npm >nul 2>&1 || (echo Install Node.js and npm. & exit /b 1)
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m pip install -r backend\requirements.txt || exit /b 1
call npm --prefix frontend ci || exit /b 1
".venv\Scripts\python.exe" generate_dataset.py || exit /b 1
".venv\Scripts\python.exe" seed_database.py || exit /b 1
echo Setup complete. Run start.bat to launch AeroSense AI.
