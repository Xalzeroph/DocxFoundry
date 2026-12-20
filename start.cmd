@echo off
setlocal
cd /d "%~dp0"
where uv >nul 2>nul || (echo Install uv from https://docs.astral.sh/uv/ first & pause & exit /b 1)
if not exist "src\docxfoundry\assets\studio\studio.js" (
  where npm.cmd >nul 2>nul || (echo Install Node.js with npm to build Studio from source. & pause & exit /b 1)
  call npm.cmd ci --prefix studio --no-audit --no-fund || (pause & exit /b 1)
  call npm.cmd run build --prefix studio || (pause & exit /b 1)
)
uv run --locked --python 3.12 --extra desktop --extra agent docxfoundry studio --native
if errorlevel 1 pause
