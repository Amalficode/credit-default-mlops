"""Generate deterministic traffic using only the three built-in examples."""
import json, sys, time
from urllib.request import urlopen, Request
from urllib.error import HTTPError

base = "http://frontend:8080"
with urlopen(base+"/static/examples.json", timeout=10) as r:
    rows = json.load(r)
invalid = "--invalid" in sys.argv
for i in range(4 if invalid else 90):
    data = {} if invalid else rows[i%3]
    req = Request(base+"/api/predict", json.dumps(data).encode(), {"Content-Type":"application/json"})
    try:
        with urlopen(req, timeout=10) as r:
            p = json.load(r)["probability"]
        if invalid or abs(p-[.15033355,.17877841,.74468][i%3]) > .00001:
            raise ValueError("Unexpected response")
        if i%10 == 0:
            print(i+1, f"{p:.2%}")
    except HTTPError as exc:
        if not invalid or exc.code != 422:
            raise
        print("Expected HTTP 422")
    time.sleep(1)
print("PASS")
