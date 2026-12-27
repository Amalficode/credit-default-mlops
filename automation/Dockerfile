FROM python:3.12-slim-bookworm AS deps
COPY requirements.txt /tmp/requirements.txt
RUN pip install --no-cache-dir --only-binary=:all: --target=/opt/credit-ml -r /tmp/requirements.txt
FROM apache/airflow:2.11.0-python3.12
COPY --from=deps /opt/credit-ml /opt/credit-ml
ENV ML_EXTRA=/opt/credit-ml ML_PYTHON=python
WORKDIR /project
ENTRYPOINT ["python","-m","automation.launch"]
