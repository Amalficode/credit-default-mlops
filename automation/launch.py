import os
import subprocess
import json
import sys
from pathlib import Path
from automation.logic import digest

root = Path(os.environ["CREDIT_ROOT"])
report = root/"reports/retraining/latest.json"
mode = sys.argv[1]
if mode not in ("demo","schedule"):
    raise SystemExit("Expected demo or schedule")
subprocess.run(["airflow","db","migrate"],check=True)
if mode=="schedule":
    os.execvp("airflow",["airflow","scheduler"])
before = digest(report) if report.exists() else None
subprocess.run(["airflow","dags","test","credit_retrain","--conf",'{"force":true}'],check=True)
if not report.exists() or before == digest(report):
    raise RuntimeError("DAG did not create a fresh report")
r=json.loads(report.read_text())
assert not r["deployed"]
print("PASS: credit_retrain |",r["status"],"| deployed=false | reports/retraining/index.html")
