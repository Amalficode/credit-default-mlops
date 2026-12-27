"""Regression tests for the supplied labelled replay."""
from pathlib import Path
import json

root = Path("reports/drift")
s = json.loads((root / "summary.json").read_text(encoding="utf-8"))
runs = s["scenarios"]
assert not any(runs["control"]["flags"].values())
assert runs["mix"]["drifted"] == 13
assert runs["concept"]["flags"] == dict(data=False,concept_proxy=True,decay=True)
assert runs["control"]["columns"] == runs["concept"]["columns"]
assert s["ab"]["changed"] == 0
assert s["ab"]["A"]["n"] + s["ab"]["B"]["n"] == 3000
assert not json.loads((root/"signal.json").read_text())["automatic_release"]
print("PASS: replay, feature shift, label shift, A/B, shadow, release policy")
