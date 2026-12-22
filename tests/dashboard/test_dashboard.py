"""No broker, gateway, real tokens or network required."""
import asyncio
import json
import os
import secrets
import unittest
from unittest.mock import AsyncMock, patch

import httpx
from fastapi.testclient import TestClient

from dashboard import app as live
from dashboard import assistant
from llm.gateway.schema import Generation
from tests.dashboard.preview import msg


class Stream(httpx.AsyncByteStream):
    def __init__(self, chunks):
        self.chunks = chunks
        self.closed = False

    async def __aiter__(self):
        for chunk in self.chunks:
            if isinstance(chunk, Exception):
                raise chunk
            yield chunk

    async def aclose(self):
        self.closed = True


class Proxy(unittest.TestCase):
    def setUp(self):
        self.key = secrets.token_hex(32)
        self.env = {"LLM_GATEWAY_URL": "http://mock.invalid/", "LLM_API_KEY": self.key}
        self.patch(patch.dict(os.environ, self.env, clear=True))
        self.mid = live.empty_machine(21)
        self.patch(patch.dict(live.machines, {"21": self.mid}))
        self.api = TestClient(live.app)
        self.addCleanup(self.api.close)
        self.received = []
        self.upstream = Stream([b'event: metadata\ndata: {}\n\n',
                                'event: generated\ndata: {"text":"°"}\n\n'.encode(),
                                b'event: metrics\ndata: {"status":"completed"}\n\n'])
        self.status = 200
        self.error = None

        async def handler(request):
            self.assertEqual(request.headers["authorization"], "Bearer " + self.key)
            self.assertEqual(str(request.url), "http://mock.invalid/generate")
            body = json.loads(request.content)
            Generation.model_validate(body)
            self.received.append(body)
            if self.error:
                raise self.error
            self.mid["rul_hours"] = 399
            return httpx.Response(self.status, headers={"content-type": "text/event-stream"},
                                  stream=self.upstream)

        self.patch(patch.object(assistant, "gateway_client",
                                lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler),
                                                          trust_env=False)))

    def patch(self, item):
        item.start()
        self.addCleanup(item.stop)

    def post(self, **fields):
        response = self.api.post("/api/llm/generate", json={"prompt": "  explain  ", **fields})
        self.assertNotIn(self.key, response.text)
        return response

    def test_context_and_sse(self):
        self.mid.update(telemetry={"volt": 0, "vibration": 4.2, "pressure": None, "not_a_field": 1},
                        last_error={"errorID": "error2"}, rul_hours=0)
        result = self.post(machine_id=21)
        self.assertEqual(result.status_code, 200)
        self.assertTrue(result.headers["content-type"].startswith("text/event-stream"))
        self.assertEqual(result.content, b"".join(self.upstream.chunks))
        self.assertTrue(self.upstream.closed)
        self.assertEqual(self.received, [dict(prompt="explain", max_tokens=128, temperature=0.0,
                         context=dict(machine_id=21, telemetry=dict(volt=0, vibration=4.2),
                                      rul_hours=0, recent_errors=["error2"]))])

    def test_snapshot_independent_of_updates(self):
        self.mid.update(telemetry={"rotate": 1.0}, last_error={"errorID": "error1"}, rul_hours=24)
        saved = assistant.machine_context(self.mid)
        self.mid["telemetry"]["rotate"] = 5.0
        self.mid["last_error"]["errorID"] = "error5"
        self.mid["rul_hours"] = 100
        self.assertEqual(saved, dict(machine_id=21, telemetry={"rotate": 1.0},
                                     rul_hours=24, recent_errors=["error1"]))

    def test_missing_only_id(self):
        self.post(machine_id=21)
        self.assertEqual(self.received[0]["context"], {"machine_id": 21})

    def test_general_omits_context(self):
        self.post(max_tokens=64)
        self.assertEqual(self.received[0], {"prompt": "explain", "max_tokens": 64, "temperature": 0.0})

    def test_invalid(self):
        for invalid in ({"prompt": "  "}, {"prompt": 3}, {"prompt": "x"*1201},
                        {"machine_id": 0}, {"machine_id": 101}, {"machine_id": True},
                        {"machine_id": "21"}, {"machine_id": 1.5}, {"context": {"rul_hours": 9}},
                        {"max_tokens": 129}, {"max_tokens": 0}):
            self.assertEqual(self.post(**invalid).status_code, 422)
        self.assertEqual(self.post(prompt="x"*8193).status_code, 413)
        res = self.api.post("/api/llm/generate", headers={"sec-fetch-site": "cross-site"},
                            json={"prompt": "hello"})
        self.assertEqual(res.status_code, 403)
        self.assertEqual(self.api.post("/api/llm/generate", content=b"error").status_code, 415)
        self.assertFalse(self.received)

    def test_disabled_or_invalid_config(self):
        for env in ({}, {"LLM_GATEWAY_URL": "http://mock.invalid"}, {"LLM_API_KEY": self.key},
                    {**self.env, "LLM_GATEWAY_URL": "http://u:p@mock.invalid"}):
            with patch.dict(os.environ, env, clear=True):
                self.assertEqual(self.post().status_code, 503)
                self.assertEqual(len(self.api.get("/api/state").json()["machines"]), 100)
                self.assertEqual(self.api.get("/health").status_code, 200)
        self.assertFalse(self.received)

    def test_upstream_status_sanitized(self):
        self.upstream = Stream([self.key.encode()])
        for code in [401, 403, 422, 500, 302]:
            self.status = code
            self.assertEqual(self.post().status_code, 502)
        self.status = 429
        self.assertEqual(self.post().status_code, 503)
        self.assertTrue(self.upstream.closed)

    def test_connection_and_timeout(self):
        self.error = httpx.ConnectError(self.key)
        self.assertEqual(self.post().status_code, 502)
        self.error = httpx.ReadTimeout(self.key)
        self.assertEqual(self.post().status_code, 504)
        self.error = None
        self.upstream = Stream([b'event: metadata\ndata: {}\n\n', httpx.ReadTimeout(self.key)])
        result = self.post()
        self.assertIn('"error": "timeout"', result.text)
        self.assertTrue(self.upstream.closed)


class Streaming(unittest.IsolatedAsyncioTestCase):
    async def test_no_buffering_busy_and_disconnect(self):
        delivered = asyncio.Event()
        disconnected = asyncio.Event()
        loop = asyncio.get_running_loop()

        class Blocked(Stream):
            async def __aiter__(self):
                yield b'event: generated\ndata: {"text":"first"}\n\n'
                await loop.create_future()

        stream = Blocked([])

        async def handler(request):
            return httpx.Response(200, headers={"Content-Type": "text/event-stream"}, stream=stream)

        async def receive():
            await disconnected.wait()
            return {"type": "http.disconnect"}

        async def send(message):
            if message.get("body"):
                delivered.set()

        def response():
            return assistant.GatewayStream(("http://fixture/generate", secrets.token_hex()), {})

        with patch.object(assistant, "gateway_client",
                          lambda: httpx.AsyncClient(transport=httpx.MockTransport(handler), trust_env=False)):
            scope = {"type": "http"}
            task = asyncio.create_task(response()(scope, receive, send))
            await asyncio.wait_for(delivered.wait(), 2)
            other = AsyncMock()
            await response()(scope, receive, other)
            self.assertEqual(other.await_args_list[0].args[0]["status"], 429)
            disconnected.set()
            await asyncio.wait_for(task, 2)
            self.assertTrue(stream.closed)
            self.assertFalse(assistant.slot.locked())


class Monitoring(unittest.TestCase):
    def test_offline_llm_replay_isolation_and_ws(self):
        nc = AsyncMock()
        with patch.dict(os.environ, {"NATS_SERVER_URL": "nats://fixture.invalid"}, clear=True), \
                patch.object(live.nats, "connect", AsyncMock(return_value=nc)), \
                patch.dict(live.state, {"replay_id": None, "messages": {}}), \
                patch.dict(live.machines, {}), patch.object(live, "retired_replays", set()), \
                TestClient(live.app) as api:
            self.assertEqual(nc.subscribe.await_count, 4)
            with api.websocket_connect("/ws") as ws:
                self.assertEqual(ws.receive_json()["machine_count"], 100)
                api.portal.call(live.on_telemetry, msg(machineID=21, volt=0))
                api.portal.call(live.on_errors, msg(machineID=21, errorID="error5"))
                api.portal.call(live.on_predictions, msg(group_id=3, predictions=[
                    {"machineID": 21, "rul_hours": 24}, {"machineID": 31, "rul_hours": 20}]))
                self.assertEqual(api.post("/api/llm/generate", json={"prompt": "x"}).status_code, 503)
                snapshot = ws.receive_json()
                self.assertEqual(snapshot["machines"]["21"]["rul_hours"], 24)
                self.assertIsNone(snapshot["machines"]["31"]["rul_hours"])
                self.assertEqual(snapshot["messages"], dict(telemetry=1, errors=1, predictions=1))
                api.portal.call(live.start_replay, "new")
                api.portal.call(live.on_telemetry, msg(machineID=21, volt=99))
                self.assertEqual(api.get("/api/state").json()["machines"]["21"], live.empty_machine(21))
                self.assertTrue(api.get("/health").json()["nats_connected"])
        nc.drain.assert_awaited_once()
