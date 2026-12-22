"""llama.cpp native API. Never relay the final frame (it echoes the prompt)."""
import json

import httpx

from .config import Settings
from .schema import Generation


class BackendError(RuntimeError):
    pass


async def ready(client: httpx.AsyncClient, cfg: Settings):
    health = await client.get("/health")
    health.raise_for_status()
    response = await client.get("/props")
    response.raise_for_status()
    props = response.json()
    if (health.json()["status"] != "ok" or props["model_alias"] != cfg.alias
            or props["total_slots"] != cfg.slots or not props["endpoint_metrics"]
            or props["default_generation_settings"]["n_ctx"] != cfg.context // cfg.slots
            or not props["build_info"].startswith(cfg.metadata()["runtime"] + "-")):
        raise BackendError("runtime_mismatch")
    return props["build_info"]


async def tokenize(client: httpx.AsyncClient, request: Generation, prompt_profile="generic"):
    rendered = await client.post("/apply-template", json={"messages": request.messages(prompt_profile)})
    rendered.raise_for_status()
    response = await client.post("/tokenize", json={
        "content": rendered.json()["prompt"], "add_special": True, "parse_special": True})
    response.raise_for_status()
    tokens = response.json()["tokens"]
    if not tokens or not isinstance(tokens, list) or not all(type(i) is int for i in tokens):
        raise BackendError("bad_tokenization")
    return tokens


async def frames(lines):
    """SSE records can cross TCP chunks. Comments/keepalives carry no tokens."""
    data = []
    async for line in lines:
        if line.startswith("data:"):
            data.append(line[5:].lstrip())
        elif not line and data:
            raw = "\n".join(data)
            data.clear()
            if raw == "[DONE]":
                break
            frame = json.loads(raw)
            if not isinstance(frame, dict) or "error" in frame:
                raise BackendError("backend_error")
            yield frame
            if frame.get("stop") is True:
                return
    raise BackendError("incomplete_stream")


async def generate(client, request, tokens, cache_prompt=False):
    params = request.parameters()
    params["n_predict"] = params.pop("max_tokens")
    params.update(prompt=tokens, stream=True, return_tokens=True, cache_prompt=cache_prompt)
    async with client.stream("POST", "/completion", json=params) as response:
        response.raise_for_status()
        async for frame in frames(response.aiter_lines()):
            yield frame
