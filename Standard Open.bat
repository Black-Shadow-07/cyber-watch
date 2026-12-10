@echo off
cd /d "%~dp0"
rem Standard: open the site with the data already saved. No news is fetched.
where py >nul 2>nul
if %errorlevel%==0 (py run.py --serve %*) else (python run.py --serve %*)
pause
