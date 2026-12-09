@echo off
rem Starts the final DECLIC on 127.0.0.1 (first free port from 8000) and opens it. Stops nothing else.
rem Python used, in order: DECLIC_PYTHON, the path written in .declic-python, ..\.venv, .venv, then "python".
cd /d "%~dp0"
set POWERSHELL_TELEMETRY_OPTOUT=1
set DOTNET_CLI_TELEMETRY_OPTOUT=1
set OTEL_SDK_DISABLED=true
set DO_NOT_TRACK=1
set "DECLIC_FINAL_PYTHON=%DECLIC_PYTHON%"
if "%DECLIC_FINAL_PYTHON%"=="" if exist "%~dp0.declic-python" set /p DECLIC_FINAL_PYTHON=<"%~dp0.declic-python"
if "%DECLIC_FINAL_PYTHON%"=="" set "DECLIC_FINAL_PYTHON=%~dp0..\.venv\Scripts\python.exe"
if not exist "%DECLIC_FINAL_PYTHON%" set "DECLIC_FINAL_PYTHON=%~dp0.venv\Scripts\python.exe"
if not exist "%DECLIC_FINAL_PYTHON%" set "DECLIC_FINAL_PYTHON=python"
"%DECLIC_FINAL_PYTHON%" -I -X utf8 -B scripts\launch_final.py --open %*
if errorlevel 1 pause
