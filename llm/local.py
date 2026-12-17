"""An isolated local server and loopback ASGI gateway for benchmarks and smoke tests."""
import asyncio
import json
import os
import platform
import socket
import subprocess
import time
from contextlib import asynccontextmanager
from dataclasses import dataclass

import httpx
import uvicorn

from .gateway.app import create_app
from .gateway.client import ready
from .gateway.config import MODEL_PATH, Settings


@dataclass
class Stack:
    backend: httpx.AsyncClient
    gateway: httpx.AsyncClient
    startup_ms: float
    config: Settings


def loopback():
    sock = socket.socket()
    sock.bind(("127.0.0.1", 0))
    return sock


@asynccontextmanager
async def local_stack(settings, model_path=MODEL_PATH, *, mock_port=None, log=None):
    """Own the child process. Never select an existing backend or use inherited credentials."""
    if settings.nats_enabled or settings.api_key:
        raise ValueError("Local runs require the isolated gateway configuration")
    with loopback() as probe:
        port = probe.getsockname()[1]
    env = dict(PATH=os.environ["PATH"], HOME="/tmp", LLM_PORT=str(port),
               LLM_MODEL_PATH=str(model_path.resolve()), LLM_SHA256=settings.sha256,
               LLM_CONTEXT=str(settings.context), LLM_THREADS=str(settings.threads),
               LLM_SLOTS=str(settings.slots))
    start = time.perf_counter()
    with subprocess.Popen(["sh", "llm/server.sh"], env=env, stderr=log, stdout=subprocess.DEVNULL) as proc:
        try:
            cfg = settings.model_copy(update=dict(backend=f"http://127.0.0.1:{port}", pid=proc.pid,
                                                  hardware=platform.system() + "-" + platform.machine()))
            async with httpx.AsyncClient(base_url=cfg.backend, trust_env=False, timeout=10) as backend:
                while True:
                    if proc.poll() is not None:
                        raise RuntimeError("Local llama-server exited during startup")
                    if time.perf_counter() - start > 180:
                        raise TimeoutError("llama-server startup timed out")
                    try:
                        await ready(backend, cfg)
                        break
                    except (httpx.ConnectError, httpx.HTTPStatusError):
                        await asyncio.sleep(0.1)
                startup_ms = (time.perf_counter() - start) * 1000
                with loopback() as sock:
                    url = f"http://127.0.0.1:{sock.getsockname()[1]}"
                    factory = None
                    if mock_port:
                        from .gateway.publisher import Publisher
                        cfg = cfg.model_copy(update={"nats_enabled": True})
                        factory = lambda: Publisher(mock_port=mock_port)
                    app = create_app(cfg, publisher_factory=factory)
                    server = uvicorn.Server(uvicorn.Config(app, log_level="warning",
                                                           access_log=False, timeout_graceful_shutdown=3))
                    task = asyncio.create_task(server.serve(sockets=[sock]))
                    try:
                        while not server.started:
                            if task.done():
                                await task
                                raise RuntimeError("Gateway startup failed")
                            await asyncio.sleep(0.01)
                        async with httpx.AsyncClient(base_url=url, trust_env=False,
                                                     timeout=cfg.timeout + 10) as gateway:
                            (await gateway.get("/health")).raise_for_status()
                            yield Stack(backend, gateway, startup_ms, cfg)
                    finally:
                        server.should_exit = True
                        await task
        finally:
            if proc.poll() is None:
                proc.terminate()
                try:
                    await asyncio.to_thread(proc.wait, 5)
                except subprocess.TimeoutExpired:
                    proc.kill()


async def collect(gateway, request):
    """Read SSE incrementally without storing any prompts or completions in reports."""
    parts, event, request_id = [], None, None
    async with gateway.stream("POST", "/generate", json=request.model_dump(exclude_none=True)) as r:
        r.raise_for_status()
        async for line in r.aiter_lines():
            if line.startswith("event: "):
                event = line[7:]
            elif line.startswith("data: "):
                data = json.loads(line[6:])
                if event == "metadata":
                    request_id = data["request_id"]
                elif event == "generated":
                    parts.append(data["text"])
                elif event == "metrics" and request_id == data["request_id"]:
                    return parts, data
    raise ValueError("Missing terminal metrics")
