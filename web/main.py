"""Static demo and same-origin gateway to the internal scoring service."""
import os
from pathlib import Path
from telemetry import instrument
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import FileResponse, Response
from fastapi.staticfiles import StaticFiles
import httpx

API = os.environ.get("BACKEND_URL", "http://backend:8000").rstrip("/")
TOKEN = os.environ.get("SERVICE_TOKEN", "")
if os.getenv("REQUIRE_TOKEN") == "1" and len(TOKEN) < 32:
    raise RuntimeError("Missing or short SERVICE_TOKEN")
static = Path(__file__).parent / "static"
app = FastAPI(openapi_url=None)
app.mount("/static", StaticFiles(directory=static), name="static")


@app.get("/")
def index():
    return FileResponse(static/"index.html")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.get("/api/health")
@app.post("/api/predict")
async def call(request: Request):
    body = b""
    if request.method == "POST":
        if request.headers.get("content-type", "").split(";")[0] != "application/json":
            raise HTTPException(415)
        async for part in request.stream():
            body += part
            if len(body) > 8192:
                raise HTTPException(413)
    headers = {"Content-Type": "application/json", "X-Service-Token": TOKEN}
    try:
        async with httpx.AsyncClient(timeout=8, trust_env=False) as c:
            r = await c.request(request.method, API + request.url.path[4:], content=body, headers=headers)
    except httpx.HTTPError as err:
        raise HTTPException(503, "Модель пока недоступна") from err
    return Response(r.content, status_code=r.status_code, media_type="application/json",
                    headers={"Cache-Control": "no-store"})

instrument(app, "frontend", "/api/predict")
