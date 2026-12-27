"""Reproducible labelled replay, explicit stress tests, offline routing and shadow."""
import argparse
import hashlib
import json
from pathlib import Path
import numpy as np
import pandas as pd
import onnxruntime as ort
from sklearn.model_selection import train_test_split
from sklearn.metrics import roc_auc_score, f1_score, brier_score_loss
from evidently import DataDefinition, Dataset, Report
from evidently.presets import DataDriftPreset
from api.main import session, vector, THRESHOLD
from drift.page import render

OUT = Path("reports/drift")
TARGET = "default.payment.next.month"
B = Path("track2/models/pd_int8.onnx")
CAT = ["SEX", "EDUCATION", "MARRIAGE", "PAY_0", "PAY_2", "PAY_3", "PAY_4", "PAY_5", "PAY_6"]


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def arm(uid):
    return hashlib.sha256(f"credit-demo-v1/{uid}".encode()).digest()[0] >= 128


def matrix(x):
    return np.asarray([vector(row) for row in x.to_dict("records")], dtype=np.float32)


def score(model, x):
    pred = model.run(["pd"], {"features":matrix(x)})[0].ravel().astype(float)
    if not np.all((0 <= pred) & (pred <= 1)):
        raise ValueError("Invalid probabilities")
    return pred


def quality(y, p):
    return {"n":len(y), "auc":float(roc_auc_score(y,p)), "f1":float(f1_score(y,p>=THRESHOLD)),
            "brier":float(brier_score_loss(y,p)), "prevalence":float(y.mean())}


def residuals(ref, cur):
    # Compare calibration residuals at similar predicted risk. Proxy, not identification.
    rows = []
    for lo,hi in zip([0,.1,.2,.3,.5], [.1,.2,.3,.5,1.001]):
        groups = [(y-p)[(p>=lo)&(p<hi)] for y,p in (ref,cur)]
        if min(map(len,groups)) < 50:
            continue
        a,b = groups
        delta = float(b.mean()-a.mean())
        se = np.sqrt(a.var(ddof=1)/len(a)+b.var(ddof=1)/len(b))
        rows.append(dict(low=lo,high=min(1,hi),n_ref=len(a),n_cur=len(b),delta=delta,
                         alarm=bool(abs(delta)>max(.05,3*se))))
    return rows


def experiment(x, y, ids, candidate):
    mask = np.array([arm(i) for i in ids])
    # Route BEFORE inference. Only the assigned result enters the A/B comparison.
    a,b = score(session,x[~mask]),score(candidate,x[mask])
    # Independent shadow pass. Both versions see every row and never change assignment.
    pa,pb = score(session,x),score(candidate,x)
    np.testing.assert_allclose(a,pa[~mask],atol=1e-5)
    np.testing.assert_allclose(b,pb[mask],atol=1e-5)
    return dict(A=quality(y[~mask],a),B=quality(y[mask],b),
                shadow_A=quality(y,pa),shadow_B=quality(y,pb),
                changed=int(((pa>=THRESHOLD)!=(pb>=THRESHOLD)).sum()),
                mae=float(abs(pa-pb).mean()),max_diff=float(abs(pa-pb).max()))


def compare(x0,x,name):
    defs = DataDefinition(numerical_columns=[c for c in x if c not in CAT],categorical_columns=CAT)
    report = Report([DataDriftPreset(drift_share=.25)]).run(
        reference_data=Dataset.from_pandas(x0.copy(),data_definition=defs),
        current_data=Dataset.from_pandas(x.copy(),data_definition=defs))
    raw = report.dict()
    save(name+"_evidently.json",raw)
    rows = []
    for m in raw["metrics"]:
        c = m["config"]
        if "column" in c:
            rows.append(dict(column=c["column"],method=c["method"],value=float(m["value"]),
                             threshold=c["threshold"],alarm=bool(m["value"]>=c["threshold"])))
    if len(rows)!=23:
        raise ValueError("Unexpected Evidently schema")
    return sorted(rows,key=lambda r:-r["value"])


def save(name, value):
    (OUT/name).write_text(json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False,default=float)+"\n",encoding="utf-8")


def main():
    OUT.mkdir(exist_ok=True,parents=True)
    data = Path("data/raw/UCI_Credit_Card.csv")
    cfg = json.loads(Path("track2/models/config.json").read_text())
    if not data.exists() or sha(data)!=cfg["sha256"]:
        raise ValueError("Restore original data/raw/UCI_Credit_Card.csv from Stage 4 (exact bytes)")
    if sha(B)!="c11a0e86b27ffbfc3c6b0ca835d651d34850739721b0a7b26782541954541650":
        raise ValueError("Check INT8 model")
    df = pd.read_csv(data)
    _,test = train_test_split(df,test_size=.2,random_state=cfg["seed"],stratify=df[TARGET])
    base,live = train_test_split(test,test_size=.5,random_state=27)
    assert len(test)==test.ID.nunique()==6000 and not set(base.ID)&set(live.ID)
    def unpack(d):
        return d.drop(columns=["ID",TARGET]).reset_index(drop=True),d[TARGET].to_numpy()
    x0,y0 = unpack(base)
    x,y = unpack(live)
    p0 = score(session,x0)
    ref = quality(y0,p0)
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    candidate = ort.InferenceSession(str(B),opts,providers=["CPUExecutionProvider"])
    result = dict(reference=ref,threshold=THRESHOLD,ab=experiment(x,y,live.ID,candidate),
                  versions={"A":sha(Path("bundle/models/pd_fp32.onnx")),"B":sha(B)},scenarios={})
    mix = live.sample(n=len(live),replace=True,weights=np.where(live.PAY_0>=2,8,1),random_state=27)
    ys = y.copy()
    low = np.flatnonzero((score(session,x)<.2)&(y==0))
    ys[np.random.default_rng(27).choice(low,450,replace=False)] = 1
    batches = {"control":(x,y),"mix":unpack(mix),"concept":(x,ys)}
    parser = argparse.ArgumentParser()
    parser.add_argument("--current",action="store_true")
    active = "control"
    if parser.parse_args().current:
        incoming = pd.read_csv("data/raw/current.csv")
        if (set(incoming)!=set(df) or len(incoming)<1000 or incoming.isna().any().any()
            or not incoming.ID.is_unique or set(df.ID)&set(incoming.ID)
            or set(incoming[TARGET])!={0,1} or not np.isfinite(incoming.drop(columns="ID").to_numpy(float)).all()):
            raise ValueError("Check batch schema, labels, size and unique new IDs")
        active = "current"
        batches[active] = unpack(incoming[df.columns])
    for name,(xx,yy) in batches.items():
        drift = compare(x0,xx,name)
        p = score(session,xx)
        metrics = quality(yy,p)
        bands = residuals((y0,p0),(yy,p))
        n = sum(r["alarm"] for r in drift)
        flags = {"data":n/23>=.25,"concept_proxy":any(r["alarm"] for r in bands),
                 "decay":ref["auc"]-metrics["auc"]>=.03 or metrics["brier"]-ref["brier"]>=.02}
        result["scenarios"][name] = dict(metrics=metrics,columns=drift,drifted=n,bands=bands,flags=flags)
        print(name,n,flags,metrics,flush=True)
    control = result["scenarios"][active]
    save("summary.json",result)
    save("signal.json",dict(source="uci_reference_replay" if active=="control" else "current.csv",
          review=any(control["flags"].values()),flags=control["flags"],automatic_release=False))
    (OUT/"index.html").write_text(render(result),encoding="utf-8")
    print(result["ab"])
    print("PASS: reports/drift/index.html")


if __name__=="__main__":
    main()
