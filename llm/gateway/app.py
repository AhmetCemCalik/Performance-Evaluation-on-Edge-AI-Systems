import asyncio
import hmac
import logging
from contextlib import asynccontextmanager
from typing import Optional

import anyio
import httpx
from fastapi import FastAPI, Header, HTTPException
from fastapi.responses import StreamingResponse

from . import client
from .config import Settings
from .metrics import Measurement, Recorder, encode, resources, snapshot
from .schema import Generation
from .prompts import identity


def sse(name, value):
    return f"event: {name}\ndata: {encode(value)}\n\n"


async def inference(http, cfg, request, measurement, queue, samples):
    measurement.event["runtime_build"] = await client.ready(http, cfg)
    tokens = await client.tokenize(http, request, cfg.prompt_profile)
    measurement.event["tokenized_prompt_tokens"] = len(tokens)
    if len(tokens) + request.max_tokens > cfg.context // cfg.slots:
        raise client.BackendError("context_exceeded")
    samples.update(await asyncio.to_thread(snapshot, cfg.pid))
    measurement.submitted()
    stream = client.generate(http, request, tokens, cfg.cache_prompt)
    try:
        async for frame in stream:
            text = measurement.observe(frame)
            if text:
                if queue.qsize() >= queue.maxsize - 1:
                    raise client.BackendError("excess_frames")
                queue.put_nowait(sse("generated", {"text": text}))
            if frame.get("stop") is True:
                if frame.get("truncated"):
                    raise client.BackendError("truncated")
                return
    finally:
        await stream.aclose()
    raise client.BackendError("incomplete_stream")


async def run(http, cfg, request, measurement, queue, recorder):
    samples = {}
    status, error = "completed", None
    try:
        await asyncio.wait_for(inference(http, cfg, request, measurement, queue, samples),
                               cfg.timeout)
    except asyncio.CancelledError:
        status, error = "cancelled", "client_disconnected"
        raise
    except (asyncio.TimeoutError, httpx.TimeoutException):
        status, error = "failed", "timeout"
    except client.BackendError as exc:
        status, error = "failed", str(exc)
    except httpx.HTTPStatusError as exc:
        status, error = "failed", f"backend_http_{exc.response.status_code}"
    except httpx.RequestError:
        status, error = "failed", "connection_error"
    except (ValueError, KeyError, TypeError, AttributeError, asyncio.QueueFull):
        status, error = "failed", "invalid_response"
    except Exception:
        status, error = "failed", "internal_error"
        logging.error("Unexpected LLM request failure")
    finally:
        event = measurement.finish(status, error)
        with anyio.CancelScope(shield=True):
            if samples:
                event.update(resources(samples, await asyncio.to_thread(snapshot, cfg.pid)))
            await recorder.record(event)
            queue.put_nowait(sse("metrics", event))


async def events(http, cfg, request, recorder):
    measurement = Measurement(cfg, request)
    # Decouple network reads from slow consumers. Each generation is capped at 2048 tokens.
    queue = asyncio.Queue(maxsize=request.max_tokens + 8)
    task = asyncio.create_task(run(http, cfg, request, measurement, queue, recorder))
    try:
        await asyncio.sleep(0)
        yield sse("metadata", {**identity(cfg.prompt_profile), "request_id": measurement.event["request_id"],
                               "model": cfg.model, "output": "model_generated",
                               "supplied_context": request.context.model_dump(exclude_none=True)
                               if request.context else None})
        while True:
            item = await queue.get()
            yield item
            if item.startswith("event: metrics"):
                return
    finally:
        with anyio.CancelScope(shield=True):
            if not task.done() and measurement.end is None:
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)


def create_app(settings=None, transport=None, publisher_factory=None):
    cfg = settings or Settings.from_env()

    @asynccontextmanager
    async def lifespan(app):
        publisher = None
        if cfg.nats_enabled:
            from .publisher import Publisher
            publisher = (publisher_factory or Publisher)()
            publisher.start()
        app.state.recorder = Recorder(cfg.metrics, publisher)
        async with httpx.AsyncClient(base_url=cfg.backend, trust_env=False,
                                     transport=transport, timeout=cfg.timeout) as http:
            app.state.http = http
            try:
                yield
            finally:
                if publisher:
                    await publisher.close()

    app = FastAPI(lifespan=lifespan, docs_url=None, redoc_url=None, openapi_url=None)

    @app.get("/health")
    async def health():
        try:
            build = await asyncio.wait_for(client.ready(app.state.http, cfg), 5)
        except Exception:
            raise HTTPException(503, "Runtime unavailable or configuration mismatch")
        return {"status": "ok", "build": build}

    @app.post("/generate")
    async def generate(request: Generation, authorization: Optional[str] = Header(None)):
        if cfg.api_key and not hmac.compare_digest(
                (authorization or "").encode(), b"Bearer " + cfg.api_key.get_secret_value().encode()):
            raise HTTPException(401, "Unauthorized")
        return StreamingResponse(events(app.state.http, cfg, request, app.state.recorder),
                                 media_type="text/event-stream",
                                 headers={"Cache-Control": "no-store", "X-Accel-Buffering": "no"})

    return app
