import json
from pathlib import Path
import unittest
from unittest.mock import patch
import httpx
from fastapi.testclient import TestClient
from api import main as backend
from web import main as frontend

examples = json.loads(Path("web/static/examples.json").read_text())


class TestScoring(unittest.TestCase):
    def setUp(self):
        self.api = TestClient(backend.app)
        self.web = TestClient(frontend.app)

    def test_health(self):
        self.assertEqual(self.api.get("/health").json()["features"], 98)

    def test_examples(self):
        for row, expected in zip(examples, [0.15033355, 0.17877841, 0.74468], strict=True):
            result = self.api.post("/predict", json=row).json()
            self.assertAlmostEqual(result["probability"], expected, places=5)
            self.assertEqual(result["prediction"], int(expected >= 0.30))

    def test_missing_extra_invalid(self):
        for row in [{}, dict(examples[0], ID=4), dict(examples[0], LIMIT_BAL=0),
                    dict(examples[0], AGE=9), dict(examples[0], PAY_0=10)]:
            self.assertEqual(self.api.post("/predict",json=row).status_code,422)

    def test_secret(self):
        with patch.object(backend, "TOKEN", "a"*40):
            self.assertEqual(self.api.post("/predict",json=examples[0]).status_code,403)
            self.assertEqual(self.api.post("/predict",json=examples[0],headers={"X-Service-Token":"a"*40}).status_code,200)

    def test_web(self):
        self.assertEqual(self.web.get("/").status_code,200)
        self.assertEqual(self.web.get("/static/examples.json").json(),examples)
        self.assertEqual(self.web.post("/api/predict",content=b"x").status_code,415)
        self.assertEqual(self.web.post("/api/predict",json={"a":"x"*8300}).status_code,413)

    def test_gateway_to_model(self):
        actual_client=httpx.AsyncClient
        def local(**opts):
            return actual_client(transport=httpx.ASGITransport(app=backend.app),**opts)
        with patch.object(frontend.httpx,"AsyncClient",local):
            self.assertEqual(self.web.get("/api/health").json()["status"],"ok")
            result=self.web.post("/api/predict",json=examples[2]).json()
            self.assertAlmostEqual(result["probability"],0.74468,places=5)


if __name__=="__main__":
    unittest.main()
