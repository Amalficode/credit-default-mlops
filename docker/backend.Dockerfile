# syntax=docker/dockerfile:1
ARG MODEL_SOURCE=bundled
FROM python:3.12-slim AS bundled
WORKDIR /bundle
COPY bundle/SHA256SUMS ./
COPY bundle/models ./models/
RUN sha256sum -c SHA256SUMS

FROM python:3.12-slim AS dvc
ENV DVC_NO_ANALYTICS=1
WORKDIR /bundle
RUN python -m pip install --no-cache-dir dvc==3.63.0 pathspec==0.12.1
COPY bundle/.dvc/config .dvc/config
COPY bundle/models.dvc bundle/examples.json.dvc bundle/SHA256SUMS ./
COPY bundle/store/ store/
COPY web/static/examples.json reference.json
RUN dvc pull models.dvc examples.json.dvc && python -c "import json; assert json.load(open('examples.json')) == json.load(open('reference.json'))" && sha256sum -c SHA256SUMS

FROM ${MODEL_SOURCE} AS artifacts

FROM python:3.12-slim AS deps
COPY api/requirements.txt /tmp/requirements.txt
RUN python -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir -r /tmp/requirements.txt

FROM python:3.12-slim AS runtime
WORKDIR /app
COPY telemetry.py ./
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 OPENBLAS_NUM_THREADS=1
COPY --from=deps /opt/venv /opt/venv
COPY --from=artifacts /bundle/models/ bundle/models/
COPY --from=artifacts /bundle/SHA256SUMS bundle/
COPY api/ api/
USER 10001:10001
RUN /opt/venv/bin/python -c "from api.main import health; assert health()['features']==98"
EXPOSE 8000
CMD ["/opt/venv/bin/python","-m","uvicorn","api.main:app","--host","0.0.0.0","--port","8000","--no-access-log"]
