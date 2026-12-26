"""Validate the exported model, then benchmark precomputed features on CPU."""
import json
import platform
import time
from pathlib import Path
from concurrent.futures import ThreadPoolExecutor

import joblib
import numpy as np
import onnx
import onnxruntime as ort
import pandas as pd
from sklearn.metrics import confusion_matrix, f1_score, precision_score, recall_score, roc_auc_score
from threadpoolctl import threadpool_limits

from .train import OUT, REPORTS, ROOT, THR, dense, split, write_json


def session(name, threads=1):
    path = OUT / (name + ".onnx")
    onnx.checker.check_model(str(path))
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = threads
    opts.inter_op_num_threads = 1
    return ort.InferenceSession(str(path), opts, providers=["CPUExecutionProvider"])


def predict(sess, batch):
    return sess.run(["pd"], {"features": batch})[0].ravel()


def validate(y, scores):
    original = scores["mlp"]
    if any(v.shape != y.shape or not np.isfinite(v).all() or v.min() < 0 or v.max() > 1
           for v in scores.values()):
        raise ValueError("Invalid probabilities")
    np.testing.assert_allclose(scores["pd_fp32"], original, rtol=0, atol=1e-5)
    results = {}
    for key, p in scores.items():
        labels = p >= THR
        results[key] = dict(auc=float(roc_auc_score(y, p)), f1=float(f1_score(y, labels)),
                            precision=float(precision_score(y, labels)), recall=float(recall_score(y, labels)),
                            confusion_matrix=confusion_matrix(y, labels).tolist(),
                            max_abs_vs_mlp=float(np.max(abs(p-original))),
                            mae_vs_mlp=float(np.mean(abs(p-original))),
                            changed_vs_mlp=int(np.sum(labels != (original >= THR))))
    for name in ("pd_fp32", "pd_int8"):
        results[name]["bytes"] = (OUT / (name + ".onnx")).stat().st_size
    if results["pd_int8"]["auc"] < results["mlp"]["auc"] - 0.005:
        raise ValueError("INT8 ROC-AUC degradation above 0.005")
    return results


def benchmark(fn, x, batch, workers):
    for i in range(50):
        fn(x[i:i+batch])

    def loop(worker):
        times = []
        for i in range(500):
            offset = ((worker * 500 + i) * batch) % (len(x) - batch + 1)
            data = x[offset:offset+batch]
            start = time.perf_counter_ns()
            fn(data)
            times.append((time.perf_counter_ns() - start) / 1000)
        return times

    with ThreadPoolExecutor(max_workers=workers) as pool:
        start = time.perf_counter()
        times = np.concatenate(list(pool.map(loop, range(workers))))
        duration = time.perf_counter() - start
    return dict(batch=batch, workers=workers, calls=len(times),
                median_us=round(float(np.median(times)), 3),
                p95_us=round(float(np.percentile(times, 95)), 3),
                rows_per_second=round(len(times)*batch/duration))


def main():
    _, _, test, y, digest = split()
    cfg = json.loads((OUT / "config.json").read_text(encoding="utf-8"))
    if digest != cfg["sha256"] or THR != cfg["threshold"]:
        raise ValueError("Dataset or threshold differs from training.")
    prep, mlp, baseline = [joblib.load(OUT / (n+".joblib")) for n in ("preprocess", "mlp", "baseline")]
    x = dense(prep.transform(test))
    fp, q = session("pd_fp32"), session("pd_int8")
    scores = {"baseline": baseline.predict_proba(test)[:, 1], "mlp": mlp.predict_proba(x)[:, 1],
              "pd_fp32": predict(fp, x), "pd_int8": predict(q, x)}
    results = validate(y, scores)
    for n in (1, 32, 256):
        np.testing.assert_allclose(predict(fp, x[:n]), scores["mlp"][:n], atol=1e-5, rtol=0)
    REPORTS.mkdir(exist_ok=True)
    write_json(REPORTS / "quality.json", results)
    print(results, flush=True)
    rows = []
    for threads in (1, 2):
        for name in ("mlp", "pd_fp32", "pd_int8"):
            if name == "mlp" and threads == 2:
                continue
            if name == "mlp":
                fn = lambda data: mlp.predict_proba(data)[:, 1]
            else:
                sess = session(name, threads)
                fn = lambda data: predict(sess, data)
            for batch in (1, 32, 256):
                for workers in (1, 4):
                    rows.append(dict(model=name, threads=threads, **benchmark(fn, x, batch, workers)))
    pd.DataFrame(rows).to_csv(REPORTS / "cpu.csv", index=False)
    cpu = platform.processor() or platform.machine()
    if Path("/proc/cpuinfo").exists():
        cpu = next((s.split(":", 1)[1].strip() for s in Path("/proc/cpuinfo").read_text().splitlines()
                    if s.startswith("model name")), cpu)
    write_json(REPORTS / "environment.json", dict(cpu=cpu, python=platform.python_version(),
               runtime=ort.__version__, provider=fp.get_providers(), platform=platform.system()))


if __name__ == "__main__":
    with threadpool_limits(limits=1):
        main()
