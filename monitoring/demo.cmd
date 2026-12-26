@echo off
setlocal
cd /d "%~dp0.."
docker compose -f compose.monitor.yaml run --rm --no-deps demo
if errorlevel 1 exit /b 1
