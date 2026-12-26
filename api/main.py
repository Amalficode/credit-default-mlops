"""Credit risk demo. The HTTP contract contains the original 23 UCI fields."""
import hashlib
import json
import os
import secrets
from pathlib import Path
from typing import Annotated
import numpy as np
import onnxruntime as ort
from telemetry import instrument
from fastapi import FastAPI, Header, HTTPException
from pydantic import BaseModel, ConfigDict, Field

ROOT = Path(__file__).resolve().parents[1] / "bundle"
for line in (ROOT / "SHA256SUMS").read_text().splitlines():
    expected, name = line.split()
    if hashlib.sha256((ROOT / name).read_bytes()).hexdigest() != expected:
        raise RuntimeError(f"Bad model checksum: {name}")
META = json.loads((ROOT / "models/schema.json").read_text(encoding="utf-8"))
THRESHOLD = META["threshold"]
MODEL = "MLP · ONNX FP32"
options = ort.SessionOptions()
options.intra_op_num_threads = 1
options.inter_op_num_threads = 1
session = ort.InferenceSession(str(ROOT / "models/pd_fp32.onnx"), options,
                               providers=["CPUExecutionProvider"])
if session.get_inputs()[0].shape[1] != META["dim"]:
    raise RuntimeError("Feature count mismatch")
TOKEN = os.getenv("SERVICE_TOKEN", "")
if os.getenv("REQUIRE_TOKEN") == "1" and len(TOKEN) < 32:
    raise RuntimeError("Missing or short SERVICE_TOKEN")

Status = Annotated[int, Field(ge=-2, le=8)]
Bill = Annotated[float, Field(ge=-100000000, le=100000000)]
Payment = Annotated[float, Field(ge=0, le=100000000)]


class Client(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True, allow_inf_nan=False)
    LIMIT_BAL: float = Field(gt=0, le=100000000)
    SEX: int = Field(ge=1, le=2)
    EDUCATION: int = Field(ge=0, le=6)
    MARRIAGE: int = Field(ge=0, le=3)
    AGE: int = Field(ge=18, le=110)
    PAY_0: Status
    PAY_2: Status
    PAY_3: Status
    PAY_4: Status
    PAY_5: Status
    PAY_6: Status
    BILL_AMT1: Bill
    BILL_AMT2: Bill
    BILL_AMT3: Bill
    BILL_AMT4: Bill
    BILL_AMT5: Bill
    BILL_AMT6: Bill
    PAY_AMT1: Payment
    PAY_AMT2: Payment
    PAY_AMT3: Payment
    PAY_AMT4: Payment
    PAY_AMT5: Payment
    PAY_AMT6: Payment


def vector(row):
    d = dict(row)
    if d["EDUCATION"] in (5, 6):
        d["EDUCATION"] = 0
    status = [d[f"PAY_{i}"] for i in (0, 2, 3, 4, 5, 6)]
    d.update(late_months_count=sum(s > 0 for s in status), max_delay=max(0, *status),
             bill_mean=sum(d[f"BILL_AMT{i}"] for i in range(1, 7))/6,
             payment_mean=sum(d[f"PAY_AMT{i}"] for i in range(1, 7))/6,
             latest_bill_to_limit=max(d["BILL_AMT1"], 0)/d["LIMIT_BAL"],
             AGE_GROUP=("18–29", "30–44", "45–59", "60+")[sum(d["AGE"] >= k for k in (30, 45, 60))])
    values = [(d[k]-m)/s for k, m, s in zip(META["numeric"], META["mean"], META["scale"], strict=True)]
    values.extend(int(d[k] == category) for k, categories in META["groups"].items()
                  for category in categories)
    return values


def infer(rows):
    x = np.asarray([vector(r) for r in rows], dtype=np.float32)
    return session.run(["pd"], {"features": x})[0].ravel()


app = FastAPI(title="Credit scoring · Track 2", version="1.0", docs_url=None, redoc_url=None)


@app.get("/health")
def health():
    return {"status": "ok", "model": MODEL, "threshold": THRESHOLD, "features": META["dim"]}


@app.post("/predict")
def predict(client: Client, x_service_token: str = Header(default="")):
    if TOKEN and not secrets.compare_digest(x_service_token.encode(), TOKEN.encode()):
        raise HTTPException(403, "Invalid token")
    p = float(infer([client.model_dump()])[0])
    if not 0 <= p <= 1:
        raise HTTPException(500, "Invalid probability")
    return {"probability": p, "threshold": THRESHOLD, "prediction": int(p >= THRESHOLD), "model": MODEL}

instrument(app, "backend", "/predict")
