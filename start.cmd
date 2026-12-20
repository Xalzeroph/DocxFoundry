@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\docxfoundry.exe" (
  where uv >nul 2>nul || (echo Install uv from https://docs.astral.sh/uv/ first & pause & exit /b 1)
  uv sync --locked --no-dev || (pause & exit /b 1)
)
".venv\Scripts\docxfoundry.exe" desktop
if errorlevel 1 pause
