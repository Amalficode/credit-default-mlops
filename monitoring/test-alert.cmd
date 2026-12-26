@echo off
setlocal
cd /d "%~dp0.."
docker compose -f compose.monitor.yaml run --rm --no-deps demo /opt/venv/bin/python -u demo.py --invalid
