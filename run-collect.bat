@echo off
cd /d "%~dp0"
rem Uses the Python that is on PATH (py launcher first, then python).
where py >nul 2>nul && (py scripts\collect.py) || (python scripts\collect.py)
echo.
echo Done. Check data.json last_run.
pause
