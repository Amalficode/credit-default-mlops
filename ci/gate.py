import json
from pathlib import Path

blocked = False
for name in ("backend", "frontend", "config"):
    report = json.loads(Path(f"scans/{name}.json").read_text())
    if not report.get("Results"):
        raise ValueError(f"No scan results for {name}")
    key = "Misconfigurations" if name == "config" else "Vulnerabilities"
    findings = [item for result in report["Results"] for item in result.get(key) or []]
    critical = [v for v in findings if v["Severity"] == "CRITICAL"]
    print(name, "HIGH + CRITICAL", len(findings), "CRITICAL", len(critical))
    blocked |= bool(critical)
raise SystemExit(int(blocked))
