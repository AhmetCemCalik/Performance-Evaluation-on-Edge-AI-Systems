"""Optional, bounded, best-effort Core NATS publication. No subscriptions."""
import asyncio
import logging
import os
from urllib.parse import urlsplit

import nats

SUBJECT = "industrial.llm.metrics"


async def on_error(_):
    logging.warning("LLM NATS transport error")


class Publisher:
    def __init__(self, connect=nats.connect, *, mock_port=None):
        self.connect = connect
        self.mock_port = mock_port
        self.nc = None
        self.queue = asyncio.Queue(maxsize=256)

    def start(self):
        self.worker = asyncio.create_task(self.publish_loop())

    def submit(self, payload):
        try:
            self.queue.put_nowait(payload)
        except asyncio.QueueFull:
            logging.warning("LLM metrics queue full, dropping publication")

    async def publish(self, payload):
        if not self.nc or not self.nc.is_connected:
            url = (f"nats://127.0.0.1:{self.mock_port}" if self.mock_port
                   else os.environ.get("NATS_SERVER_URL", ""))
            address = urlsplit(url)
            if (address.scheme not in ("nats", "tls") or not address.hostname
                    or address.username is not None):
                raise ValueError("Missing or invalid NATS_SERVER_URL")
            opts = dict(servers=[url], name="industrial-llm-gateway", connect_timeout=2,
                        allow_reconnect=False, max_reconnect_attempts=0, error_cb=on_error)
            if not self.mock_port and os.getenv("NATS_CREDS_PATH"):
                opts["user_credentials"] = os.environ["NATS_CREDS_PATH"]
            self.nc = await self.connect(**opts)
        await self.nc.publish(SUBJECT, payload)
        await self.nc.flush(timeout=1)

    async def publish_loop(self):
        while True:
            payload = await self.queue.get()
            try:
                await asyncio.wait_for(self.publish(payload), 4)
            except Exception:
                logging.warning("LLM NATS publication unavailable")
            finally:
                self.queue.task_done()

    async def close(self):
        try:
            await asyncio.wait_for(self.queue.join(), 2)
        except asyncio.TimeoutError:
            logging.warning("Pending LLM publications dropped at shutdown")
        self.worker.cancel()
        await asyncio.gather(self.worker, return_exceptions=True)
        if self.nc:
            try:
                await asyncio.wait_for(self.nc.close(), 2)
            except Exception:
                logging.warning("LLM NATS shutdown failed")
