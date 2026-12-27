FROM python:3.12-slim
COPY requirements.txt /tmp/deps.txt
RUN pip install --no-cache-dir -r /tmp/deps.txt
CMD ["python", "-m", "drift.run"]
