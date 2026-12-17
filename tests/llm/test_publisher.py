import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from fastapi.testclient import TestClient

from llm.gateway.app import create_app
from llm.gateway.config import Settings
from llm.gateway.publisher import Publisher
from tests.llm.test_gateway import backend


class Publication(unittest.TestCase):
    def execute(self, connect, enabled=True, stream=None):
        with tempfile.TemporaryDirectory() as temp:
            cfg = Settings(nats_enabled=enabled, metrics=Path(temp) / "events")
            transport = backend(cfg, stream) if stream else backend(cfg)
            with patch.dict(os.environ, {"NATS_SERVER_URL": "nats://127.0.0.1:4222"}, clear=True), \
                    patch("llm.gateway.publisher.Publisher", lambda: Publisher(connect)), \
                    TestClient(create_app(cfg, transport)) as api:
                response = api.post("/generate", json={"prompt": "private prompt"})
                self.assertEqual(response.status_code, 200)
            return json.loads(cfg.metrics.read_text())

    def test_publication(self):
        for stream, status in [(None, "completed"), (b": ping\n\n", "failed")]:
            connect = AsyncMock()
            event = self.execute(connect, stream=stream)
            self.assertEqual(event["status"], status)
            nc = connect.return_value
            nc.publish.assert_awaited_once()
            subject, data = nc.publish.await_args.args
            self.assertEqual(subject, "industrial.llm.metrics")
            self.assertEqual(json.loads(data), event)
            self.assertNotIn(b"private", data)
            nc.close.assert_awaited_once()

    def test_failure_isolated(self):
        with self.assertLogs(level="WARNING"):
            event = self.execute(AsyncMock(side_effect=OSError()))
        self.assertEqual(event["status"], "completed")

    def test_off(self):
        connect = AsyncMock()
        self.execute(connect, enabled=False)
        connect.assert_not_awaited()
