@echo off
cd /d "%~dp0"
start "" /min cmd /c "python server.py"
timeout /t 3 >nul
start "" msedge --app=http://localhost:8000
exit
