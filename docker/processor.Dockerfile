FROM python:3.11-slim

WORKDIR /app

RUN pip install --no-cache-dir nats-py nkeys numpy aiohttp

COPY scripts/processor.py scripts/processor.py
COPY scripts/feature_engineering.py scripts/feature_engineering.py
COPY scripts/inference_client.py scripts/inference_client.py
COPY rul_features.json rul_features.json

CMD ["python", "scripts/processor.py"]
