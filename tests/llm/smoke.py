"""Explicit real-model smoke test. Run with python -m tests.llm.smoke."""
import asyncio
import argparse
import json
from pathlib import Path
from uuid import uuid4

from llm.gateway.config import PROFILES, Settings
from llm.gateway.schema import Generation
from llm.local import collect, local_stack


async def mock_broker(reader, writer, inbox):
    """Only the Core NATS commands emitted by this publisher."""
    try:
        writer.write(b'INFO {"server_id":"mock","version":"2.10.0","proto":1,'
                     b'"max_payload":1048576,"headers":true}\r\n')
        await writer.drain()
        while True:
            command = await reader.readline()
            if not command:
                break
            if command.startswith(b"PUB "):
                _, subject, size = command.split()
                payload = await reader.readexactly(int(size) + 2)
                inbox.put_nowait((subject.decode(), json.loads(payload)))
            elif command.startswith(b"PING"):
                writer.write(b"PONG\r\n")
                await writer.drain()
    finally:
        writer.close()


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=PROFILES, default="0.5b")
    name = parser.parse_args().profile
    path = Path("benchmarks/results/llm") / ("smoke-" + uuid4().hex + ".jsonl")
    inbox = asyncio.Queue()
    broker = await asyncio.start_server(lambda r, w: mock_broker(r, w, inbox), "127.0.0.1", 0)
    port = broker.sockets[0].getsockname()[1]
    cfg = Settings.for_profile(name, metrics=path)
    async with broker, local_stack(cfg, PROFILES[name].path, mock_port=port) as stack:
        (await stack.backend.get("/metrics")).raise_for_status()
        pieces, event = await collect(stack.gateway, Generation(
            prompt="What is three plus four? Answer in a full sentence.", max_tokens=32))
        print("".join(pieces))
        print(json.dumps(event, indent=2))
        assert event["status"] == "completed"
        assert len(pieces) > 1 and "".join(pieces).strip()
        assert event["total_latency_ms"] >= event["ttft_ms"] > 0
        assert event["prompt_tokens"] == event["tokenized_prompt_tokens"] > 0
        assert event["completion_tokens"] > 1 and event["prefill_ms"] > 0
        assert event["decode_tokens_per_second"] > 0
        assert json.loads(path.read_text()) == event
        assert await asyncio.wait_for(inbox.get(), 5) == ("industrial.llm.metrics", event)
        # Drop the next stream after one generated piece. The backend must be released.
        async with stack.gateway.stream("POST", "/generate", json={
                "prompt": "Write a long list of inspection topics.", "max_tokens": 256}) as r:
            async for line in r.aiter_lines():
                if line == "event: generated":
                    break
        subject, cancelled = await asyncio.wait_for(inbox.get(), 5)
        assert subject == "industrial.llm.metrics" and cancelled["status"] == "cancelled"
        assert [json.loads(s) for s in path.read_text().splitlines()] == [event, cancelled]
        assert inbox.empty()
        print("Verified", path)


if __name__ == "__main__":
    asyncio.run(main())
