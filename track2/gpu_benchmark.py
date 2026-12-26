"""Measure the same synthetic batches on CPU and CUDA. No user dataset required."""
import csv
import hashlib
import json
import platform
import subprocess
import time
from pathlib import Path

import numpy as np
import onnxruntime as ort


def make_session(model, provider, profile=False):
    opts = ort.SessionOptions()
    opts.intra_op_num_threads = 1
    opts.inter_op_num_threads = 1
    opts.enable_profiling = profile
    sess = ort.InferenceSession(str(model), opts, providers=[provider])
    if sess.get_providers()[0] != provider:
        raise RuntimeError(f"Недоступен {provider}. Замер отменён.")
    sess.disable_fallback()
    return sess


def measure(cpu, sess, data):
    run = lambda: sess.run(["pd"], {"features": data})[0]
    ref = cpu.run(["pd"], {"features": data})[0]
    result = run()
    np.testing.assert_allclose(result, ref, rtol=0, atol=1e-4)
    for _ in range(50):
        run()
    samples = []
    for _ in range(500):
        start = time.perf_counter_ns()
        run()
        samples.append((time.perf_counter_ns() - start) / 1000)
    return dict(batch=len(data), calls=len(samples), median_us=round(float(np.median(samples)), 3),
                p95_us=round(float(np.percentile(samples, 95)), 3),
                rows_per_second=round(1e6*len(data)/np.mean(samples)),
                max_abs_vs_cpu=float(np.max(abs(result-ref))))


def main(model=Path("track2/models/pd_fp32.onnx"), output=Path("cpu_gpu.csv")):
    if "CUDAExecutionProvider" not in ort.get_available_providers():
        raise RuntimeError("Нужна среда GPU и onnxruntime-gpu. Результат с CPU не подставляется.")
    if hasattr(ort, "preload_dlls"):
        ort.preload_dlls()
    gpu_name = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=name", "--format=csv,noheader"], text=True
    ).splitlines()[0]
    cpu_name = platform.processor() or platform.machine()
    if Path("/proc/cpuinfo").exists():
        cpu_name = next((s.split(":", 1)[1].strip() for s in Path("/proc/cpuinfo").read_text().splitlines()
                         if s.startswith("model name")), cpu_name)
    cpu = make_session(model, "CPUExecutionProvider")
    rng = np.random.default_rng(42)
    batches = [rng.normal(size=(n, cpu.get_inputs()[0].shape[1])).astype(np.float32)
               for n in (1, 32, 256, 1024)]
    check = make_session(model, "CUDAExecutionProvider", profile=True)
    check.run(None, {"features": batches[1]})
    profile = Path(check.end_profiling())
    events = json.loads(profile.read_text())
    profile.unlink()
    if not any(e.get("args", {}).get("provider") == "CUDAExecutionProvider"
               and e["args"].get("op_name") in ("Gemm", "FusedGemm", "MatMul", "FusedMatMul")
               for e in events):
        raise RuntimeError("Профиль не подтвердил матричные вычисления на GPU.")
    gpu = make_session(model, "CUDAExecutionProvider")
    digest = hashlib.sha256(model.read_bytes()).hexdigest()
    rows = []
    for data in batches:
        for sess, hw in ((cpu, cpu_name), (gpu, gpu_name)):
            row = dict(device=hw, provider=sess.get_providers()[0], **measure(cpu, sess, data),
                       runtime=ort.__version__, model_sha256=digest)
            rows.append(row)
            print(row["provider"], row["batch"], "p95", row["p95_us"], "µs")
    with output.open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0].keys())
        writer.writeheader()
        writer.writerows(rows)
    print("Сохранено", output)


if __name__ == "__main__":
    main()
