import os

import uvicorn

from .app import create_app
from .config import Settings


def main():
    cfg = Settings.from_env()
    bind = os.getenv("LLM_GATEWAY_BIND", "127.0.0.1")
    if bind not in ("127.0.0.1", "::1") and not cfg.api_key:
        raise SystemExit("LLM_API_KEY is required for a non-loopback gateway")
    uvicorn.run(create_app(cfg), host=bind, port=18080, access_log=False)


if __name__ == "__main__":
    main()
