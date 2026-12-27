"""One training cycle per ISO week, changed dataset or changed active alarm."""
import hashlib
import json
from pathlib import Path


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, data):
    path.parent.mkdir(parents=True,exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(data,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    tmp.replace(path)


def decide(week, batch, alarm, previous, forced=False):
    causes = []
    if forced:
        causes.append("manual")
    if previous.get("week") != week:
        causes.append("weekly")
    if batch and batch != previous.get("batch"):
        causes.append("new_data")
    if alarm and alarm != previous.get("alarm"):
        causes.append("drift")
    return causes


def snapshot(root):
    batch = root/"data/raw/current.csv"
    signal = root/"reports/drift/signal.json"
    values = json.loads(signal.read_text(encoding="utf-8"))
    if not isinstance(values["review"], bool):
        raise ValueError("Invalid drift signal")
    return dict(batch=digest(batch) if batch.exists() else None,
                alarm=digest(signal) if values["review"] else None)
