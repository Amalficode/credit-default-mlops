"""Train an isolated ONNX candidate. The serving bundle is always read-only."""
import json
import sys
import shutil
from pathlib import Path

import numpy as np
import pandas as pd
import onnx
import onnxruntime as ort
from sklearn.metrics import roc_auc_score, f1_score, brier_score_loss
from sklearn.model_selection import train_test_split
from track2 import train as model
from automation.logic import digest, write

ROOT = Path.cwd()
OUT = ROOT/"reports/retraining"
BUNDLE = ROOT/"bundle/models"
DATA = ROOT/"data/raw"
TARGET = model.TARGET


def inputs(plan):
    path = DATA/"UCI_Credit_Card.csv"
    cfg = json.loads((ROOT/"track2/models/config.json").read_text())
    if digest(path)!=cfg["sha256"]:
        raise ValueError("UCI checksum mismatch")
    df = pd.read_csv(path)
    train,test = train_test_split(df,**model.PARAMS["prepare"],stratify=df[TARGET])
    original = train.drop(columns=["ID",TARGET])
    prep = model.create_pipeline()[:-1].fit(original)
    if plan["batch"]:
        batch = DATA/"current.csv"
        if digest(batch)!=plan["batch"]:
            raise ValueError("Batch changed")
        new = pd.read_csv(batch)
        if (set(new)!=set(df) or len(new)<1000 or not new.ID.is_unique or set(df.ID)&set(new.ID)
            or set(new[TARGET])!={0,1} or new.isna().any().any()
            or not np.isfinite(new.drop(columns="ID").to_numpy(float)).all()):
            raise ValueError("Invalid labelled batch or reused ID")
        train = pd.concat([train,new[df.columns]],ignore_index=True)
    if set(train.ID)&set(test.ID) or len(test)!=6000:
        raise ValueError("Training/test overlap")
    def transform(part):
        x = model.dense(prep.transform(part.drop(columns=["ID",TARGET])))
        if x.shape[1]!=98 or not np.isfinite(x).all():
            raise ValueError("Feature mismatch")
        return x,part[TARGET].to_numpy()
    return transform(train),transform(test),cfg


def predict(path,x):
    onnx.checker.check_model(str(path))
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    p = ort.InferenceSession(str(path),opts,providers=["CPUExecutionProvider"]).run(["pd"],{"features":x})[0].ravel()
    if len(p)!=len(x) or not np.all((0<=p)&(p<=1)):
        raise ValueError("Invalid ONNX output")
    return p.astype(float)


def quality(y,p):
    return dict(auc=float(roc_auc_score(y,p)),f1=float(f1_score(y,p>=model.THR)),
                brier=float(brier_score_loss(y,p)))


def gate(a,b):
    return (b["auc"]>=a["auc"]-.005 and b["f1"]>=a["f1"]-.01 and b["brier"]<=a["brier"]+.005)


def run(stage,plan):
    work = OUT/"runs"/plan["key"]
    work.mkdir(parents=True,exist_ok=True)
    candidate = work/"pd_fp32.onnx"
    champion = BUNDLE/"pd_fp32.onnx"
    if stage=="train":
        (x,y),(xt,_),cfg = inputs(plan)
        model.OUT = work
        net,_ = model.fit_epochs(x,y,cfg["best_epoch"])
        model.export(net,False)
        np.testing.assert_allclose(predict(candidate,xt),net.predict_proba(xt)[:,1],atol=1e-5,rtol=0)
        shutil.copyfile(BUNDLE/"schema.json",work/"schema.json")
        print("ONNX export and parity PASS",len(x),len(xt))
    elif stage=="evaluate":
        (x,_),(xt,yt),cfg = inputs(plan)
        for line in (BUNDLE.parent/"SHA256SUMS").read_text().splitlines():
            expected,name = line.split()
            if digest(BUNDLE.parent/name)!=expected:
                raise ValueError("Serving bundle integrity check failed")
        a,b = [quality(yt,predict(path,xt)) for path in (champion,candidate)]
        passed = gate(a,b)
        record=dict(plan=plan,train=len(x),test=len(xt),epochs=cfg["best_epoch"],
                    incumbent=a,candidate=b,sha256=digest(candidate),incumbent_sha256=digest(champion),
                    gate=passed,status="review" if passed else "rejected",deployed=False)
        write(work/"metrics.json",record)
        print(a,b,record["status"])
    elif stage=="register":
        record=json.loads((work/"metrics.json").read_text())
        if record["plan"]!=plan or record["sha256"]!=digest(candidate) or record["incumbent_sha256"]!=digest(champion):
            raise ValueError("Artifact mismatch")
        write(OUT/"latest.json",record)
        from automation.page import render
        render(record,OUT/"index.html")
        print("REGISTERED",record["status"],"deployed=false")
    else:
        raise ValueError(stage)


if __name__=="__main__":
    run(sys.argv[1],json.loads(sys.argv[2]))
