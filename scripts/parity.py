"""Compare the serving pipeline with the original on every held-out observation."""
import json
from pathlib import Path
import joblib
import numpy as np
from track2.train import split, dense
from api.main import Client, infer, vector, THRESHOLD, session

_, _, test, _, _ = split()
pipe = joblib.load("track2/models/preprocess.joblib")
original = dense(pipe.transform(test))
rows = [Client.model_validate(row).model_dump() for row in test.to_dict("records")]
proposed = np.asarray([vector(row) for row in rows], dtype=np.float32)
np.testing.assert_allclose(original, proposed, atol=1e-6, rtol=0)
a = session.run(["pd"], {"features": original})[0].ravel()
b = infer(rows)
np.testing.assert_allclose(a, b, atol=1e-6, rtol=0)
np.testing.assert_array_equal(a >= THRESHOLD, b >= THRESHOLD)
report = dict(rows=len(rows), features=proposed.shape[1], max_feature_delta=float(np.max(abs(original-proposed))),
              max_probability_delta=float(np.max(abs(a-b))), changed_labels=int(np.sum((a>=THRESHOLD)!=(b>=THRESHOLD))))
print(report)
Path("reports/parity.json").write_text(json.dumps(report,indent=2)+"\n")
