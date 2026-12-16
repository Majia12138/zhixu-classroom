@echo off
setlocal
cd /d "%~dp0"
call npm.cmd --prefix web ci --no-fund --no-audit || exit /b 1
call npm.cmd --prefix mobile ci --no-fund --no-audit || exit /b 1
call web\node_modules\.bin\vue-tsc.cmd -p web --noEmit || exit /b 1
call npm.cmd --prefix web run build || exit /b 1
call npm.cmd --prefix mobile run build || exit /b 1
