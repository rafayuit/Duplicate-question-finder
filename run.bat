@echo off
REM Double-click this file to start the Duplicate Question Finder web app.
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
    echo Creating virtual environment and installing packages, please wait...
    python -m venv .venv || goto :error
    ".venv\Scripts\python.exe" -m pip install -r requirements.txt || goto :error
)
if not exist "data\trigram_index.npz" (
    echo No dataset imported yet. Run:  .venv\Scripts\python scripts\import_data.py data\raw\questions.csv
    pause
    exit /b 1
)
".venv\Scripts\python.exe" server.py --open %*
pause
exit /b 0

:error
echo Setup failed. See the message above.
pause
exit /b 1
