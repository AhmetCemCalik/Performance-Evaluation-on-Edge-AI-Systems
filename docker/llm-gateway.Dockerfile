FROM python:3.12-slim-bookworm
WORKDIR /app
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 LLM_GATEWAY_BIND=0.0.0.0 \
    LLM_METRICS=/data/events.jsonl
COPY llm/requirements.txt /app/llm/requirements.txt
RUN pip install --no-cache-dir -r llm/requirements.txt \
    && mkdir /data && chown 10002:10002 /data
COPY llm/__init__.py /app/llm/
COPY llm/profiles.tsv /app/llm/
COPY llm/gateway/*.py /app/llm/gateway/
USER 10002:10002
HEALTHCHECK --interval=15s --timeout=7s --start-period=90s --retries=4 \
  CMD ["python", "-c", "import urllib.request as u; u.urlopen('http://127.0.0.1:18080/health', timeout=6)"]
ENTRYPOINT ["python", "-m", "llm.gateway"]
