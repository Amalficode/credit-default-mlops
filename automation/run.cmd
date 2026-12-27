@echo off
setlocal
cd /d "%~dp0.."
if not exist "data\raw\UCI_Credit_Card.csv" (
  echo Restore data\raw\UCI_Credit_Card.csv from Stage 4 first.
  exit /b 1
)
docker compose -f compose.airflow.yaml run --build --rm airflow demo
if errorlevel 1 exit /b 1
start "" "reports\retraining\index.html"
