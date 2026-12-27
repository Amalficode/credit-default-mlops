@echo off
setlocal
cd /d "%~dp0.."
if not exist "data\raw\UCI_Credit_Card.csv" (
  echo Missing data\raw\UCI_Credit_Card.csv - restore the original Stage 4 CSV.
  exit /b 1
)
docker compose -f compose.drift.yaml run --build --rm drift
if errorlevel 1 exit /b 1
start "" "reports\drift\index.html"
