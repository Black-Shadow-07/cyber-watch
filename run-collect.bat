@echo off
cd /d "%~dp0"
"C:\Users\CONTENT PC\AppData\Local\Python\bin\python.exe" scripts\collect.py
echo.
echo Done. Check data.json last_run.
pause
