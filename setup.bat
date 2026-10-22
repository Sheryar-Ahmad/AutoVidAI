@echo off
setlocal
cd /d "%~dp0"
python -c "import sys; sys.exit(0 if sys.version_info >= (3,11) else 1)"
if errorlevel 1 (
  echo Python 3.11 or newer is required. Install it from python.org and enable Add Python to PATH.
  pause
  exit /b 1
)
if not exist ".venv\Scripts\python.exe" python -m venv .venv
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" -m pip install -r requirements-desktop.txt -r requirements-optional.txt
if errorlevel 1 goto :failed
".venv\Scripts\python.exe" -c "from autovid_ai.database import Database; Database(); print('Database ready')"
if errorlevel 1 goto :failed
echo.
echo Setup complete. Double-click start.bat to open AutoVidAI.
echo No system PATH changes, paid API accounts, or large AI downloads are required.
pause
exit /b 0
:failed
echo Setup failed. Check the error above and your internet connection, then run setup.bat again.
pause
exit /b 1
