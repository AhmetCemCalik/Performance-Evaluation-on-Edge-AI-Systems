FROM python:3.11-slim

WORKDIR /app

RUN pip install --no-cache-dir nats-py nkeys

COPY scripts/producer.py scripts/producer.py
COPY PdM_telemetry.csv PdM_telemetry.csv
COPY PdM_machines.csv PdM_machines.csv
COPY PdM_errors.csv PdM_errors.csv

CMD ["python", "scripts/producer.py", "--interval", "0.5"]
