import asyncio
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock

import httpx
from fastapi.testclient import TestClient
from pydantic import ValidationError

from llm.gateway.app import create_app, events
from llm.gateway.config import Settings
from llm.gateway.metrics import Measurement, Recorder, resources
from llm.gateway.schema import Generation

REQUEST = Generation(prompt="private request", context={"machine_id": 25, "age": 16})
FINAL = {"stop": True, "tokens_evaluated": 3, "tokens_predicted": 3, "prompt": "private echo",
         "timings": {"predicted_n": 3, "predicted_ms": 40, "prompt_n": 3, "prompt_ms": 10}}
STREAM = (': ping\r\n\r\ndata: {"content":"ä","tokens":[12],"stop":false}\n\n'
          'data: {"content":"OK","tokens":[13,14]}\n\ndata: ' + json.dumps(FINAL) + '\n\n').encode()


class Chunks(httpx.AsyncByteStream):
    def __init__(self, content):
        self.content = content

    async def __aiter__(self):
        for i in range(0, len(self.content), 3):
            yield self.content[i:i+3]


def backend(cfg, content=STREAM):
    async def handle(request):
        path = request.url.path
        if path == "/completion":
            if isinstance(content, Exception):
                raise content
            if content is None:
                await asyncio.sleep(60)
            return httpx.Response(200, stream=Chunks(content))
        data = {
            "/health": {"status": "ok"},
            "/props": dict(model_alias=cfg.alias, total_slots=1, endpoint_metrics=True,
                           default_generation_settings={"n_ctx": 2048}, build_info="b11429-test"),
            "/apply-template": {"prompt": "rendered"},
            "/tokenize": {"tokens": [1, 2, 3]},
        }
        return httpx.Response(200, json=data[path])
    return httpx.MockTransport(handle)


class Timing(unittest.TestCase):
    def test_measurements(self):
        m = Measurement(Settings(), REQUEST, iter([0, 1, 1.1, 1.2, 1.5, 1.6]).__next__)
        m.submitted()
        m.observe({"content": "", "tokens": []})
        m.observe({"content": "", "tokens": [7]})
        m.observe(FINAL)
        e = m.finish("completed")
        self.assertAlmostEqual(e["ttft_ms"], 200)
        self.assertAlmostEqual(e["total_latency_ms"], 500)
        self.assertEqual(e["prefill_ms"], 10)
        self.assertEqual(e["decode_tokens_per_second"], 50)
        self.assertEqual(e["completion_tokens"], 3)
        self.assertEqual(e["prompt_tokens"], 3)
        self.assertEqual(e["prefill_tokens_per_second"], 300)

    def test_missing(self):
        m = Measurement(Settings(), REQUEST)
        m.submitted()
        m.observe({"stop": True})
        e = m.finish("completed")
        for key in ("prompt_tokens", "completion_tokens", "decode_ms", "ttft_ms",
                    "decode_tokens_per_second", "prefill_ms", "inference_cpu_pct"):
            self.assertIsNone(e[key])

    def test_reported_preferred(self):
        m = Measurement(Settings(), REQUEST)
        m.runtime({"timings": {"predicted_n": 6, "predicted_ms": 10, "predicted_per_second": 495}})
        self.assertEqual(m.event["decode_tokens_per_second"], 495)
        self.assertEqual(m.event["decode_rate_source"], "runtime")

    def test_cpu(self):
        result = resources(dict(cpu=1, time=1, system=(7, 3)), dict(cpu=3, time=2, system=(11, 4)))
        self.assertEqual(result["inference_cpu_pct"], 200)
        self.assertEqual(result["gateway_host_cpu_pct"], 75)

    def test_config(self):
        for bad in [dict(backend="ftp://host"), dict(backend="http://a:b@host"),
                    dict(slots=3), dict(threads=0), dict(timeout=-1), dict(quantization="Q8"),
                    dict(api_key="short")]:
            with self.assertRaises(ValidationError):
                Settings(**bad)


class Gateway(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.path = Path(tmp.name) / "metrics.jsonl"

    def gateway(self, content=STREAM, **kwargs):
        cfg = Settings(metrics=self.path, **kwargs)
        return TestClient(create_app(cfg, backend(cfg, content)))

    def test_validation(self):
        with self.gateway() as api:
            for bad in [{}, {"prompt": " "}, {"prompt": "x", "max_tokens": -1},
                        {"prompt": "x", "context": {"machine_id": 5, "fake": 3}},
                        {"prompt": "x", "temperature": "1"}]:
                self.assertEqual(api.post("/generate", json=bad).status_code, 422)
            self.assertFalse(self.path.exists())

    def test_auth(self):
        with self.gateway(api_key="x"*25) as api:
            self.assertEqual(api.post("/generate", json={"prompt": "ok"}).status_code, 401)

    def test_stream(self):
        with self.gateway() as api:
            self.assertEqual(api.get("/health").status_code, 200)
            r = api.post("/generate", json=REQUEST.model_dump())
        self.assertEqual(r.text.count("event: generated"), 2)
        self.assertEqual(json.loads(r.text.split("event: generated\ndata: ")[1])["text"], "ä")
        self.assertNotIn("private", r.text)
        self.assertNotIn("rul_hours", r.text)
        e = json.loads(self.path.read_text())
        self.assertNotIn("private", self.path.read_text())
        self.assertNotIn("machine_id", e)
        self.assertEqual(e["status"], "completed")
        self.assertEqual(e["observed_stream_tokens"], 3)

    def test_industrial_stream(self):
        from llm.gateway.prompts import identity, PROMPTS
        cfg = Settings(metrics=self.path, prompt_profile="industrial")
        transport = backend(cfg)

        async def inspect(request):
            if request.url.path == "/apply-template":
                messages = json.loads(request.content)["messages"]
                self.assertEqual(messages[0]["content"], PROMPTS["industrial"])
                self.assertEqual(messages[1], REQUEST.messages()[1])
            return await transport.handle_async_request(request)

        with TestClient(create_app(cfg, httpx.MockTransport(inspect))) as api:
            result = api.post("/generate", json=REQUEST.model_dump())
        frames = [json.loads(line[6:]) for line in result.text.splitlines() if line.startswith("data: ")]
        self.assertEqual(frames[-1]["status"], "completed")
        for event in (frames[0], frames[-1], json.loads(self.path.read_text())):
            self.assertTrue(identity("industrial").items() <= event.items())

    def test_errors(self):
        for content, expected in [(STREAM[:60], "incomplete_stream"),
                                  (httpx.ConnectError("private"), "connection_error"),
                                  (b"data: invalid\n\n", "invalid_response"),
                                  (None, "timeout")]:
            with self.gateway(content, timeout=0.15) as api:
                r = api.post("/generate", json={"prompt": "test"})
            e = json.loads(self.path.read_text().splitlines()[-1])
            self.assertIn("event: metrics", r.text)
            self.assertEqual(e["status"], "failed")
            self.assertEqual(e["error"], expected)

    def test_limits(self):
        with self.gateway() as api:
            api.post("/generate", json={"prompt": "test", "max_tokens": 2048})
        self.assertEqual(json.loads(self.path.read_text())["error"], "context_exceeded")


class Disconnect(unittest.IsolatedAsyncioTestCase):
    async def test_cancelled(self):
        cfg = Settings()
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "events"
            pub = Mock()
            async with httpx.AsyncClient(transport=backend(cfg, None), base_url=cfg.backend) as http:
                stream = events(http, cfg, REQUEST, Recorder(path, pub))
                await stream.__anext__()
                await asyncio.sleep(.02)
                await stream.aclose()
            self.assertEqual(json.loads(path.read_text())["status"], "cancelled")
            pub.submit.assert_called_once()
