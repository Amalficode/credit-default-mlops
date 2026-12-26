"""Check the real frontend, gateway, schema and three reference predictions."""
import json
import math
from pathlib import Path
import sys
import urllib.request

base = f"http://127.0.0.1:{int(sys.argv[1])}"
def call(path, row=None):
    data = json.dumps(row).encode() if row is not None else None
    req = urllib.request.Request(base + path, data=data, headers={"Content-Type":"application/json"})
    with urllib.request.urlopen(req, timeout=10) as res:
        return json.load(res)

health = call("/api/health")
if health["status"] != "ok" or health["features"] != 98:
    raise ValueError("Unexpected health response")
rows = call("/static/examples.json")
if rows != json.loads(Path("web/static/examples.json").read_text()):
    raise ValueError("Wrong frontend examples")
for row, expected in zip(rows, [0.15033355, 0.17877841, 0.74468], strict=True):
    out = call("/api/predict", row)
    if not math.isclose(out["probability"], expected, abs_tol=1e-5) or out["prediction"] != int(expected >= .30):
        raise ValueError("Unexpected risk score")
    print(f"PASS {out['probability']:.2%}")
