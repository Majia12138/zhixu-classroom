@echo off
setlocal
cd /d "%~dp0"
if exist ".venv\Scripts\python.exe" .venv\Scripts\python.exe -X utf8 run.py --stop
