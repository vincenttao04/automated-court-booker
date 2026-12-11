@echo off
cd /d "%~dp0"
if not exist logs mkdir logs

rem Packaged app (court-booker.exe) if present, otherwise the repo's virtual environment
if exist "%~dp0court-booker.exe" (
    "%~dp0court-booker.exe" >> logs\run.log 2>&1
) else (
    "%~dp0venv\Scripts\python.exe" main.py >> logs\run.log 2>&1
)
