"""Explicit local fixtures only. Start with python -m tests.dashboard.preview."""
import asyncio
import json
import os
import secrets
from types import SimpleNamespace
from unittest.mock import AsyncMock, patch

import httpx
import uvicorn
from fastapi.responses import HTMLResponse

from dashboard import app as live
from dashboard import assistant


def msg(**fields):
    return SimpleNamespace(data=json.dumps(dict(replay_id="local-fixture", **fields)).encode())


class DemoStream(httpx.AsyncByteStream):
    def __init__(self, payload):
        self.payload = payload

    async def __aiter__(self):
        context = self.payload.get("context")
        yield b'event: metadata\ndata: {"model":"Local fixture"}\n\n'
        await asyncio.sleep(.4)
        text = ("Fixture only · " + ("General question." if not context else
                f"Machine {context['machine_id']}, supplied RUL estimate {context.get('rul_hours')} hours.")
                + " 🔧 <b>Plain text</b>")
        for word in text.split(' '):
            record = ("event: generated\r\ndata: " + json.dumps({"text": word + " "}, ensure_ascii=False)
                      + "\r\n\r\n").encode()
            for i in range(0, len(record), 3):
                yield record[i:i+3]
            await asyncio.sleep(.15)
        yield b'event: metrics\ndata: {"model":"Local fixture","status":"completed"}\n\n'


async def upstream(request):
    return httpx.Response(200, headers={"content-type": "text/event-stream"},
                          stream=DemoStream(json.loads(request.content)))


async def tick():
    count = 0
    while True:
        count += 1
        await live.on_telemetry(msg(machineID=21, volt=count, rotate=0, pressure=98.2, vibration=40.8,
                                    datetime="2015-02-03 14:00:00"))
        await live.on_predictions(msg(group_id=10, datetime="2015-02-03 14:00:00",
                                      predictions=[{"machineID": 100, "rul_hours": 24 if count % 2 else 72}]))
        await asyncio.sleep(.7)


async def connect(**unused):
    await live.on_replay_started(msg())
    for group in range(1, 11):
        ids = range(group * 10 - 9, group * 10 + 1)
        readings = [0, 24, 72, None, 23.99, 71.99, 100, 85, 96, 123]
        values = []
        for mid in ids:
            rul = readings[(mid-1 + 3*(group-1)) % 10]
            if rul is not None:
                values.append({"machineID": mid, "rul_hours": rul})
            await live.on_telemetry(msg(machineID=mid, volt=172.2, rotate=511.3, pressure=98.2,
                                        vibration=40.8, datetime="2015-02-03 14:00:00"))
        await live.on_predictions(msg(group_id=group, predictions=values, datetime="2015-02-03 14:00:00"))
    await live.on_errors(msg(machineID=21, errorID="error1", datetime="2015-02-03 13:00:00"))
    task = asyncio.create_task(tick())
    nc = AsyncMock()
    nc.drain.side_effect = lambda: task.cancel()
    return nc


async def demo_home():
    html = (live.BASE / "static/index.html").read_text()
    return HTMLResponse(html.replace("Predictive maintenance", "LOCAL TEST FIXTURES")
                        .replace("    EdgeOps", "    EdgeOps · Test")
                        .replace("<title>", "<title>LOCAL FIXTURES · "))


if __name__ == "__main__":
    for route in live.app.routes:
        if getattr(route, "path", "") == "/":
            route.dependant.call = demo_home
    env = dict(NATS_SERVER_URL="nats://127.0.0.1:4222", LLM_GATEWAY_URL="http://fixture.invalid",
               LLM_API_KEY=secrets.token_hex(24))
    with patch.dict(os.environ, env, clear=True), patch.object(live.nats, "connect", connect), \
            patch.object(assistant, "gateway_client",
                         lambda: httpx.AsyncClient(transport=httpx.MockTransport(upstream), trust_env=False)):
        uvicorn.run(live.app, host="127.0.0.1", port=18731, log_level="warning")
