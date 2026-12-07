@echo off
cd /d "%~dp0"
set POWERSHELL_TELEMETRY_OPTOUT=1
set DOTNET_CLI_TELEMETRY_OPTOUT=1
set OTEL_SDK_DISABLED=true
set DO_NOT_TRACK=1
set "DECLIC_FINAL_PYTHON=%~dp0..\.venv\Scripts\python.exe"
if not exist "%DECLIC_FINAL_PYTHON%" set "DECLIC_FINAL_PYTHON=%~dp0.venv\Scripts\python.exe"
if not exist "%DECLIC_FINAL_PYTHON%" set "DECLIC_FINAL_PYTHON=python"
"%DECLIC_FINAL_PYTHON%" -I -X utf8 -B scripts\launch_final.py --open %*
if errorlevel 1 pause
