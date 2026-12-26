FROM python:3.12-slim AS deps
COPY web/requirements.txt /tmp/requirements.txt
RUN python -m venv /opt/venv && /opt/venv/bin/pip install --no-cache-dir -r /tmp/requirements.txt
FROM python:3.12-slim AS runtime
WORKDIR /app
COPY telemetry.py ./
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1
COPY --from=deps /opt/venv /opt/venv
COPY web/ web/
USER 10001:10001
RUN /opt/venv/bin/python -c "from web.main import static; assert (static/'index.html').is_file()"
EXPOSE 8080
CMD ["/opt/venv/bin/python","-m","uvicorn","web.main:app","--host","0.0.0.0","--port","8080","--no-access-log"]
