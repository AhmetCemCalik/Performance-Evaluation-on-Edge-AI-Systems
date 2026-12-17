"""Backend wall clocks, llama.cpp counters and sampled resources are separate."""
import asyncio
import json
import logging
import math
import platform
import time
from datetime import datetime, timezone
from uuid import uuid4

import psutil


def number(value):
    if type(value) in (int, float) and math.isfinite(value) and value >= 0:
        return value
    return None


def count(value):
    return value if type(value) is int and value >= 0 else None


def rate(n, ms):
    return n * 1000 / ms if n is not None and ms else None


def snapshot(pid):
    result = dict(time=time.perf_counter(), cpu=None, rss=None, system=None, used=None)
    try:
        cpu = psutil.cpu_times()
        # Exclude guest time already included in Linux user/nice.
        total = sum(cpu) - getattr(cpu, "guest", 0) - getattr(cpu, "guest_nice", 0)
        result["system"] = total, cpu.idle + getattr(cpu, "iowait", 0)
        mem = psutil.virtual_memory()
        result["used"] = mem.total - mem.available
        if pid:
            proc = psutil.Process(pid)
            if "llama-server" in proc.name():
                times = proc.cpu_times()
                result.update(cpu=times.user + times.system, rss=proc.memory_info().rss)
    except (OSError, psutil.Error, NotImplementedError):
        pass
    return result


def resources(before, after):
    values = dict(gateway_host_cpu_pct=None, gateway_host_used_bytes=after.get("used"),
                  inference_cpu_pct=None, inference_rss_bytes=after.get("rss"))
    if before.get("system") and after.get("system"):
        total, idle = (b - a for a, b in zip(before["system"], after["system"]))
        if total > 0 and 0 <= idle <= total:
            values["gateway_host_cpu_pct"] = 100 * (1 - idle / total)
    if before.get("cpu") is not None and after.get("cpu") is not None:
        elapsed = after["time"] - before["time"]
        if elapsed > 0 and after["cpu"] >= before["cpu"]:
            values["inference_cpu_pct"] = 100 * (after["cpu"] - before["cpu"]) / elapsed
    return values


class Measurement:
    def __init__(self, cfg, request, clock=time.perf_counter):
        self.clock = clock
        self.created = clock()
        self.start = self.first = self.last = self.end = None
        self.event = dict(
            **cfg.metadata(), **request.parameters(), schema_version=1, request_id=uuid4().hex,
            timestamp=datetime.now(timezone.utc).isoformat(), gateway_arch=platform.machine(),
            status="failed", error=None, runtime_build=None, prompt_tokens=None,
            completion_tokens=None, prefill_tokens=None, prefill_ms=None, decode_ms=None,
            prefill_tokens_per_second=None, decode_tokens_per_second=None, cached_tokens=None,
            decode_rate_source=None, prefill_rate_source=None, stop_type=None,
            observed_stream_tokens=0, first_text_ms=None, timings_source="llama.cpp /completion",
            wall_clock_source="gateway perf_counter", **resources({}, {}))

    def submitted(self):
        self.start = self.clock()

    def observe(self, frame):
        now = self.clock()
        ids = frame.get("tokens") or []
        text = frame.get("content", "")
        if not isinstance(text, str) or not isinstance(ids, list):
            raise ValueError("invalid frame")
        if ids or text:
            if self.first is None:
                self.first = now
            self.last = now
            self.event["observed_stream_tokens"] += len(ids)
        if text and self.event["first_text_ms"] is None:
            self.event["first_text_ms"] = (now - self.start) * 1000
        if frame.get("stop") is True:
            self.end = now
            self.runtime(frame)
        return text

    def runtime(self, frame):
        t = frame.get("timings") or {}
        prompt = count(t.get("prompt_n"))
        generated = count(t.get("predicted_n"))
        completion = count(frame.get("tokens_predicted"))
        self.event.update(
            prompt_tokens=count(frame.get("tokens_evaluated")),
            completion_tokens=completion if completion is not None else generated,
            prefill_tokens=prompt, cached_tokens=count(t.get("cache_n")),
            prefill_ms=number(t.get("prompt_ms")), decode_ms=number(t.get("predicted_ms")),
            stop_type=frame.get("stop_type") if frame.get("stop_type") in
            ("eos", "limit", "word", "none") else None)
        # b11429 produces token one from prompt logits. Only N-1 decode steps.
        steps = generated - 1 if generated and generated > 1 else None
        for name, key, n in (("prefill", "prompt", prompt), ("decode", "predicted", steps)):
            reported = number(t.get(key + "_per_second"))
            calculated = rate(n, self.event[name + "_ms"])
            if reported or calculated:
                self.event[name + "_tokens_per_second"] = reported or calculated
                self.event[name + "_rate_source"] = "runtime" if reported else "derived_runtime"

    def finish(self, status, error=None):
        now = self.clock()
        end = self.end if self.end is not None else now
        duration = (self.last - self.first) * 1000 if self.first is not None else None
        n = self.event["observed_stream_tokens"]
        self.event.update(
            status=status, error=error, gateway_elapsed_ms=(end - self.created) * 1000,
            total_latency_ms=(end - self.start) * 1000 if self.start is not None else None,
            ttft_ms=(self.first - self.start) * 1000 if self.first is not None else None,
            observed_stream_ms=duration,
            observed_tokens_per_second=rate(n - 1, duration) if n > 1 else None)
        return self.event


def encode(event):
    return json.dumps(event, allow_nan=False, separators=(",", ":"))


class Recorder:
    def __init__(self, path, publisher=None):
        self.path = path
        self.publisher = publisher
        self.lock = asyncio.Lock()

    def append(self, line):
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as f:
            f.write(line + "\n")

    async def record(self, event):
        line = encode(event)
        try:
            async with self.lock:
                await asyncio.to_thread(self.append, line)
        except OSError:
            logging.error("LLM metric file unavailable")
        if self.publisher:
            try:
                self.publisher.submit(line.encode())
            except Exception:
                logging.warning("LLM metrics publication failed")
