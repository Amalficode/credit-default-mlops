"""Reproduce the original split, select the epoch on validation, refit and export."""
import hashlib
import json
from pathlib import Path

import joblib
import numpy as np
import onnx
import pandas as pd
from onnx import TensorProto, helper, numpy_helper
from sklearn.metrics import log_loss
from sklearn.model_selection import train_test_split
from sklearn.neural_network import MLPClassifier
from threadpoolctl import threadpool_limits

from src.models.pipeline import create_pipeline

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "track2/models"
REPORTS = ROOT / "track2/reports"
TARGET = "default.payment.next.month"
PARAMS = json.loads((ROOT / "params.json").read_text(encoding="utf-8"))
SEED = PARAMS["prepare"]["random_state"]
THR = PARAMS["train"]["threshold"]


def split():
    path = ROOT / "data/raw/UCI_Credit_Card.csv"
    df = pd.read_csv(path)
    if len(df) != 30000 or not df.ID.is_unique or set(df[TARGET]) != {0, 1}:
        raise ValueError("Check UCI schema, IDs and labels.")
    a, b = train_test_split(df, **PARAMS["prepare"], stratify=df[TARGET])
    if set(a.ID) & set(b.ID):
        raise ValueError("Train/test overlap.")
    for name, part in [("train", a), ("test", b)]:
        old = ROOT / f"data/processed/{name}.csv"
        if old.exists():
            pd.testing.assert_frame_equal(part.reset_index(drop=True), pd.read_csv(old))
    return (a.drop(columns=["ID", TARGET]), a[TARGET].to_numpy(),
            b.drop(columns=["ID", TARGET]), b[TARGET].to_numpy(),
            hashlib.sha256(path.read_bytes()).hexdigest())


def dense(x):
    return np.ascontiguousarray(x.toarray() if hasattr(x, "toarray") else x, dtype=np.float32)


def write_json(path, obj):
    path.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8")


def network():
    return MLPClassifier(hidden_layer_sizes=(64, 32), activation="relu", solver="adam",
                         batch_size=256, alpha=0.01, random_state=SEED, shuffle=False)


def fit_epochs(x, y, epochs, validation=None):
    rng = np.random.default_rng(SEED)
    net = network()
    losses = []
    for _ in range(epochs):
        idx = rng.permutation(len(y))
        net.partial_fit(x[idx], y[idx], classes=np.array([0, 1]))
        if validation is not None:
            vx, vy = validation
            losses.append(float(log_loss(vy, net.predict_proba(vx)[:, 1].astype(float))))
    return net, losses


def export(net, quantized):
    """Export dense layers, optionally storing per-output-channel INT8 weights."""
    nodes, initializers = [], []
    source = "features"
    for i, (w, bias) in enumerate(zip(net.coefs_, net.intercepts_)):
        w = w.astype(np.float32)
        name = f"W{i}"
        if quantized:
            scale = np.maximum(np.max(np.abs(w), axis=0) / 127, 1e-12).astype(np.float32)
            q = np.clip(np.rint(w / scale), -127, 127).astype(np.int8)
            names = [name + s for s in ("_i8", "_scale", "_zero")]
            for value, key in zip((q, scale, np.zeros_like(scale, dtype=np.int8)), names):
                initializers.append(numpy_helper.from_array(value, key))
            nodes.append(helper.make_node("DequantizeLinear", names, [name], axis=1))
        else:
            initializers.append(numpy_helper.from_array(w, name))
        initializers.append(numpy_helper.from_array(bias.astype(np.float32), f"b{i}"))
        nodes.append(helper.make_node("Gemm", [source, name, f"b{i}"], [f"z{i}"]))
        last = i == len(net.coefs_) - 1
        source = "pd" if last else f"h{i}"
        nodes.append(helper.make_node("Sigmoid" if last else "Relu", [f"z{i}"], [source]))
    inp = helper.make_tensor_value_info("features", TensorProto.FLOAT, [None, net.n_features_in_])
    pred = helper.make_tensor_value_info("pd", TensorProto.FLOAT, [None, 1])
    graph = helper.make_graph(nodes, "CreditDefaultMLP", [inp], [pred], initializers)
    model = helper.make_model(graph, opset_imports=[helper.make_opsetid("", 17)], ir_version=9)
    onnx.checker.check_model(model)
    onnx.save(model, OUT / ("pd_int8.onnx" if quantized else "pd_fp32.onnx"))


def main():
    OUT.mkdir(exist_ok=True, parents=True)
    REPORTS.mkdir(exist_ok=True, parents=True)
    x, y, xt, yt, digest = split()
    tx, vx, ty, vy = train_test_split(x, y, test_size=0.2, stratify=y, random_state=SEED)
    prep = create_pipeline()[:-1]
    _, losses = fit_epochs(dense(prep.fit_transform(tx)), ty, 25, (dense(prep.transform(vx)), vy))
    best = int(np.argmin(losses)) + 1
    base = create_pipeline(C=PARAMS["train"]["C"]).fit(x, y)
    prep = base[:-1]
    features = dense(prep.transform(x))
    net, _ = fit_epochs(features, y, best)
    for name, obj in [("preprocess", prep), ("mlp", net), ("baseline", base)]:
        joblib.dump(obj, OUT / (name + ".joblib"))
    for quant in (False, True):
        export(net, quant)
    cfg = dict(seed=SEED, sha256=digest, threshold=THR, train=len(y), test=len(yt),
               fit=len(ty), validation=len(vy), best_epoch=best, validation_log_loss=losses,
               input_columns=list(x.columns), layers=[features.shape[1], 64, 32, 1])
    write_json(OUT / "config.json", cfg)
    print("Selected epoch", best, "layers", cfg["layers"])


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()
