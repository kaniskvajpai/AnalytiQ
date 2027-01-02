@echo off
setlocal
cd /d "%~dp0"
call SETUP.bat
if errorlevel 1 exit /b 1
".venv\Scripts\python.exe" -m retail.pipeline all
if errorlevel 1 exit /b 1
echo Open artifacts\current\dashboard.html for verified warehouse preview.
echo Open powerbi_retail\AnalytiQ_Retail.pbip in Power BI Desktop.
start "" "%~dp0artifacts\current\dashboard.html"
