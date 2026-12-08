@echo off
rem Preview the timers page with live realm data (falls back to the sample if the realm API is unreachable).
title Raid timers preview - live data
where python >nul 2>nul || (echo Python was not found on PATH. Install Python 3 and try again. & pause & exit /b 1)
python -I "%~dp0dev\serve.py" --port 8765 --open
if errorlevel 1 pause
