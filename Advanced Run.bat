@echo off
cd /d "%~dp0"
rem Advanced: fetch new news and read full articles, update predictions, then open the site.
where py >nul 2>nul
if %errorlevel%==0 (py run.py %*) else (python run.py %*)
pause
