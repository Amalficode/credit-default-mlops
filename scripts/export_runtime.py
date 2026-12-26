"""Export fitted transformations from the project's trusted training artifacts."""
import hashlib
import json
from pathlib import Path
import joblib
import shutil

src = Path("track2/models")
dst = Path("bundle/models")
dst.mkdir(exist_ok=True, parents=True)
config = json.loads((src/"config.json").read_text())
pipeline = joblib.load(src / "preprocess.joblib")[-1]
scaler = pipeline.named_transformers_["num"]["scaler"]
encoder = pipeline.named_transformers_["cat"]["onehot"]
meta = dict(threshold=config["threshold"], fields=config["input_columns"],
            dim=config["layers"][0], numeric=pipeline.transformers_[0][2],
            mean=scaler.mean_.tolist(), scale=scaler.scale_.tolist(),
            groups=dict(zip(pipeline.transformers_[1][2], [c.tolist() for c in encoder.categories_])))
shutil.copyfile(src/"pd_fp32.onnx", dst/"pd_fp32.onnx")
(dst/"schema.json").write_text(json.dumps(meta,ensure_ascii=False,indent=2)+"\n", encoding="utf-8")
Path("bundle/SHA256SUMS").write_text("".join(
    hashlib.sha256(f.read_bytes()).hexdigest()+"  models/"+f.name+"\n"
    for f in [dst/"pd_fp32.onnx",dst/"schema.json"]),encoding="ascii")
