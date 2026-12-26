"""Bounded metrics and asynchronous, best-effort delivery to local Loki."""
import json
import os
import queue
import threading
import time
import urllib.request

from fastapi import Response
from prometheus_client import (CollectorRegistry, Counter, Histogram, ProcessCollector,
                               generate_latest, CONTENT_TYPE_LATEST)


def instrument(app, service, path):
    registry = CollectorRegistry()
    ProcessCollector(registry=registry)
    requests = Counter("credit_requests", "Scoring attempts", ["status"], registry=registry)
    latency = Histogram("credit_duration_seconds", "Scoring handler time", registry=registry,
                        buckets=(.001,.0025,.005,.01,.025,.05,.1,.25,.5,1,2,5,10))
    lost = Counter("credit_log_dropped", "Undelivered events", registry=registry)
    for code in ("2xx", "4xx", "5xx"):
        requests.labels(code)
    url = os.getenv("CREDIT_LOKI_URL")
    events = queue.Queue(512)
    lock = threading.Lock()
    worker = None

    def send():
        client = urllib.request.build_opener(urllib.request.ProxyHandler({}))
        while True:
            event = events.get()
            try:
                payload = {"streams":[{"stream":{"service":service},
                                        "values":[[str(time.time_ns()),event]]}]}
                req = urllib.request.Request(url, data=json.dumps(payload).encode(),
                                             headers={"Content-Type":"application/json"})
                with client.open(req, timeout=2):
                    pass
            except Exception:
                lost.inc()

    @app.get("/metrics", include_in_schema=False)
    def metrics():
        return Response(generate_latest(registry), headers={"Content-Type":CONTENT_TYPE_LATEST})

    @app.middleware("http")
    async def observe(request, call_next):
        nonlocal worker
        if request.url.path != path or request.method != "POST":
            return await call_next(request)
        start = time.perf_counter()
        status = 500
        try:
            response = await call_next(request)
            status = response.status_code
            return response
        finally:
            elapsed = time.perf_counter() - start
            requests.labels(f"{status//100}xx").inc()
            latency.observe(elapsed)
            if url:
                event = json.dumps({"event":"predict","status":status,"ms":round(1000*elapsed,3)})
                with lock:
                    if worker is None:
                        worker = threading.Thread(target=send, daemon=True)
                        worker.start()
                try:
                    events.put_nowait(event)
                except queue.Full:
                    lost.inc()
