@echo off
rem Preview the timers page with the saved sample data in dev\sample-resets.json (no network needed).
title Raid timers preview - sample data
where python >nul 2>nul || (echo Python was not found on PATH. Install Python 3 and try again. & pause & exit /b 1)
python -I "%~dp0dev\serve.py" --port 8766 --offline --open
if errorlevel 1 pause
