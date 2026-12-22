"""One authenticated upstream stream per dashboard worker. No NATS dependency."""
import json
import math
import os
from typing import Optional
from urllib.parse import urlsplit

import anyio
import httpx
from fastapi import HTTPException, Request
from fastapi.responses import JSONResponse, Response
from pydantic import BaseModel, ConfigDict, Field, ValidationError

MAX_BODY = 8192
slot = anyio.Lock()


class Question(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True)
    prompt: str = Field(min_length=1, max_length=1200)
    machine_id: Optional[int] = Field(None, ge=1, le=100)
    max_tokens: int = Field(128, ge=1, le=128)


def machine_context(machine):
    """Copy only the fields accepted by the gateway, preserving numeric zero."""
    context = {"machine_id": machine["machineID"]}
    rul = machine.get("rul_hours")
    if type(rul) in (int, float) and math.isfinite(rul) and rul >= 0:
        context["rul_hours"] = rul
    telemetry = machine.get("telemetry") or {}
    values = {k: telemetry[k] for k in ("volt", "rotate", "pressure", "vibration")
              if type(telemetry.get(k)) in (float, int) and math.isfinite(telemetry[k])}
    if values:
        context["telemetry"] = values
    error = (machine.get("last_error") or {}).get("errorID")
    if isinstance(error, (str, int)) and str(error).strip():
        context["recent_errors"] = [str(error)[:128]]
    return context


def gateway_config():
    origin = os.getenv("LLM_GATEWAY_URL", "").strip().rstrip("/")
    key = os.getenv("LLM_API_KEY", "").strip()
    if not key or not key.isascii() or not key.isprintable() or " " in key:
        return None
    try:
        url = urlsplit(origin)
        if (url.scheme in ("http", "https") and url.hostname and url.port != 0
                and not any(ch.isspace() for ch in origin)
                and url.username is None and not url.path and not url.query and not url.fragment):
            return origin + "/generate", key
    except ValueError:
        pass
    return None


async def question_from(request):
    if request.headers.get("sec-fetch-site") in ("cross-site", "same-site"):
        raise HTTPException(403, "Use the dashboard to send questions.")
    if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
        raise HTTPException(415, "Expected JSON.")
    body = bytearray()
    try:
        with anyio.fail_after(10):
            async for chunk in request.stream():
                if len(body) + len(chunk) > MAX_BODY:
                    raise HTTPException(413, "Request too large.")
                body.extend(chunk)
        return Question.model_validate_json(body)
    except TimeoutError:
        raise HTTPException(408, "Request timed out.") from None
    except ValidationError:
        raise HTTPException(422, "Enter a question of 1–1200 characters and a valid machine.") from None


def gateway_client():
    return httpx.AsyncClient(timeout=httpx.Timeout(90, connect=5), trust_env=False)


def failed(code):
    return ('event: metrics\ndata: ' + json.dumps({"status": "failed", "error": code}) + '\n\n').encode()


class GatewayStream(Response):
    """Watch disconnects even while waiting for headers or the first token."""

    def __init__(self, config, payload):
        super().__init__(media_type="text/event-stream", headers={
            "Cache-Control": "no-store", "X-Accel-Buffering": "no"})
        del self.headers["content-length"]
        self.config = config
        self.payload = payload

    async def __call__(self, scope, receive, send):
        try:
            slot.acquire_nowait()
        except anyio.WouldBlock:
            return await JSONResponse({"detail": "Assistant busy. Try again shortly."}, 429)(
                scope, receive, send)
        try:
            async with anyio.create_task_group() as tasks:
                async def watch():
                    while (await receive())["type"] != "http.disconnect":
                        pass
                    tasks.cancel_scope.cancel()

                tasks.start_soon(watch)
                try:
                    await self.relay(scope, receive, send)
                finally:
                    tasks.cancel_scope.cancel()
        finally:
            slot.release()

    async def relay(self, scope, receive, send):
        url, key = self.config
        started = False
        client = gateway_client()
        upstream = None
        try:
            with anyio.fail_after(185):
                req = client.build_request("POST", url, json=self.payload, headers={
                    "Authorization": "Bearer " + key, "Accept": "text/event-stream"})
                upstream = await client.send(req, stream=True)
                if upstream.status_code != 200:
                    if upstream.status_code in (429, 503):
                        return await JSONResponse({"detail": "Assistant busy or unavailable."}, 503)(
                            scope, receive, send)
                    raise ValueError("upstream status")
                if upstream.headers.get("content-type", "").split(";")[0] != "text/event-stream":
                    raise ValueError("upstream media type")
                await send({"type": "http.response.start", "status": 200, "headers": self.raw_headers})
                started = True
                async for piece in upstream.aiter_bytes():
                    await send({"type": "http.response.body", "body": piece, "more_body": True})
                await send({"type": "http.response.body", "body": b""})
                return
        except (httpx.TimeoutException, TimeoutError):
            code, status, message = "timeout", 504, "Assistant request timed out."
        except (httpx.HTTPError, httpx.InvalidURL, ValueError):
            code, status, message = "gateway_error", 502, "Cannot reach the assistant. Check gateway configuration."
        finally:
            with anyio.CancelScope(shield=True):
                if upstream is not None:
                    await upstream.aclose()
                await client.aclose()
        if started:
            await send({"type": "http.response.body", "body": b"\n\n" + failed(code)})
        else:
            await JSONResponse({"detail": message}, status)(scope, receive, send)


async def generate(request: Request, machines):
    config = gateway_config()
    if not config:
        raise HTTPException(503, "Assistant is not configured. Machine monitoring is still available.")
    question = await question_from(request)
    payload = {"prompt": question.prompt, "max_tokens": question.max_tokens, "temperature": 0.0}
    if question.machine_id is not None:
        payload["context"] = machine_context(machines[str(question.machine_id)])
    return GatewayStream(config, payload)
