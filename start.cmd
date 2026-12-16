@echo off
setlocal
cd /d "%~dp0"
if not exist ".venv\Scripts\python.exe" (
  py -3.13 -m venv .venv || goto fail
)
.venv\Scripts\python.exe -c "import fastapi,uvicorn,sqlalchemy,psycopg,openpyxl,argon2,qrcode,PIL,tzdata,multipart,httpx,websockets" 2>nul
if errorlevel 1 .venv\Scripts\python.exe -m pip install -r requirements.txt || goto fail
.venv\Scripts\python.exe -X utf8 run.py --lan --open
if errorlevel 1 goto fail
exit /b
:fail
echo Check Python 3.13 and the local port. See README.md for help.
pause
exit /b 1
