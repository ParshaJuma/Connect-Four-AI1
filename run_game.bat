@echo off
cd /d "%~dp0"
where py >nul 2>nul && (py main.py) || (python main.py)
if errorlevel 1 (
  echo.
  echo Game could not start. Install Python 3.8+ from python.org and tick "Add to PATH".
  pause
)
