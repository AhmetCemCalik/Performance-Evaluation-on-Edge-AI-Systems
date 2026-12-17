FROM ghcr.io/ggml-org/llama.cpp:server-b11429
WORKDIR /app
COPY llm/server.sh /app/server.sh
COPY llm/profile.sh /app/profile.sh
COPY llm/profiles.tsv /app/profiles.tsv
ENV LLM_BINARY=/app/llama-server LLM_BIND=0.0.0.0 HOME=/tmp \
    LLM_MODEL_DIR=/models
USER 10001:10001
HEALTHCHECK --interval=15s --timeout=5s --start-period=90s --retries=4 \
  CMD curl -fsS "http://127.0.0.1:${LLM_PORT:-18081}/health" || exit 1
ENTRYPOINT ["/bin/sh", "/app/server.sh"]
