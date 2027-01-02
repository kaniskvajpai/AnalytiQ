@echo off
setlocal
cd /d "%~dp0"
call SETUP.bat
if errorlevel 1 exit /b 1
if not exist "runtime\replay_demo" mkdir "runtime\replay_demo"
echo [%date% %time%] Historical incremental replay >> "runtime\replay_demo\scheduler.log"
".venv\Scripts\python.exe" -m retail.pipeline next --runtime "runtime\replay_demo" --artifacts "artifacts\replay_demo" >> "runtime\replay_demo\scheduler.log" 2>&1
exit /b %errorlevel%
