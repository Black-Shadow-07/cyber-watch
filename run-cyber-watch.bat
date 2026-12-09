@echo off
cd /d "%~dp0"
rem Collect news, update predictions and open the site. Needs Python 3.10+ (python.org).
where py >nul 2>nul
if %errorlevel%==0 (py run.py %*) else (python run.py %*)
pause
