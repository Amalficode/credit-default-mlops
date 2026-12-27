"""DAG imports only Airflow and standard Python packages."""
import json
import os
import subprocess
from pathlib import Path
from datetime import timedelta

import pendulum
from airflow import DAG
from airflow.operators.python import PythonOperator, ShortCircuitOperator
from automation.logic import decide, snapshot, write

ROOT = Path(os.environ["CREDIT_ROOT"])
OUT = ROOT / "reports/retraining"
STATE = OUT / "state.json"


def trigger(**ctx):
    previous = json.loads(STATE.read_text()) if STATE.exists() else {}
    week = ctx["data_interval_end"].in_timezone("UTC").strftime("%G-W%V")
    snap = snapshot(ROOT)
    causes = decide(week, **snap, previous=previous,forced=ctx["dag_run"].conf.get("force") is True)
    if not causes:
        if previous.get("alarm") and not snap["alarm"]:
            write(STATE,dict(previous,alarm=None))
        print("No changes. Training skipped.")
        return False
    import hashlib
    run_key = hashlib.sha256(ctx["run_id"].encode()).hexdigest()[:16]
    return dict(week=week,causes=causes,key=run_key,**snap)


def execute(stage, **ctx):
    plan = ctx["ti"].xcom_pull(task_ids="check_triggers")
    if snapshot(ROOT) != {k:plan[k] for k in ("batch","alarm")}:
        raise RuntimeError("Inputs changed during cycle. Retry on next schedule.")
    env = os.environ.copy()
    env["PYTHONPATH"] = str(ROOT)
    env.update(OPENBLAS_NUM_THREADS="1",OMP_NUM_THREADS="1",MKL_NUM_THREADS="1")
    if os.getenv("ML_EXTRA"):
        env["PYTHONPATH"] += os.pathsep+os.environ["ML_EXTRA"]
    subprocess.run([os.environ["ML_PYTHON"],"-m","automation.worker",stage,json.dumps(plan)],
                   cwd=ROOT,env=env,check=True)
    if stage=="register":
        write(STATE,{k:plan[k] for k in ("week","alarm","batch")})


with DAG("credit_retrain", start_date=pendulum.datetime(2025,1,1,tz="UTC"),
         schedule="15 * * * *", catchup=False, max_active_runs=1,
         is_paused_upon_creation=False, tags=["credit","track2"],
         default_args={"retries":0,"execution_timeout":timedelta(minutes=15)}) as dag:
    check = ShortCircuitOperator(task_id="check_triggers",python_callable=trigger)
    def step(name):
        return PythonOperator(task_id=name,python_callable=execute,op_kwargs={"stage":name})
    check >> step("train") >> step("evaluate") >> step("register")
