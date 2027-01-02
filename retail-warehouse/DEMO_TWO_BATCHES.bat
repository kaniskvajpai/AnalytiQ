@echo off
setlocal
cd /d "%~dp0"
call SETUP.bat
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m retail.pipeline schedule --runtime "runtime\replay_demo" --artifacts "artifacts\replay_demo" --interval 1 --max-runs 2
if errorlevel 1 exit /b 1
start "" "%~dp0artifacts\replay_demo\current\dashboard.html"
