"""One bounded phase against an existing gateway. No process management."""
import argparse
import asyncio
import hashlib
import json
import math
import os
import re
import time
import uuid
from pathlib import Path

import httpx

from llm.stream import events

HERE = Path(__file__).resolve().parent
PINS = HERE / "profiles.tsv" if (HERE / "profiles.tsv").exists() else HERE.parents[1] / "llm/profiles.tsv"
PROFILES = {}
for line in PINS.read_text().splitlines():
    key, model, revision, _, sha, _, *second = line.split("\t")
    PROFILES[key] = dict(model=model, revision=revision, sha256=sha, quantization="Q4_K_M")
    if second:
        PROFILES[key]["second_sha256"] = second[1]
TASKS = json.loads((HERE / "industrial-v1.json").read_text())
PHASES = {
    "pilot": (["turkey"], 5, 2),
    "primary": (["p128-o32"], 20, 2),
    "prompt": (["p256-o32", "p512-o32", "p768-o32"], 5, 1),
    "completion": (["p128-o64", "p128-o128"], 5, 1),
    "industrial": (["high", "medium", "low", "voltage", "error", "missing-rul",
                    "missing-pressure", "zero"], 3, 1),
}
RUNTIME = dict(runtime="b11429", threads=1, threads_batch=1, context=1024, slots=1,
               context_per_slot=1024, batch=512, ubatch=256, gpu_layers=0, cache_prompt=False)
FATAL = {"prompt_mismatch", "authorization", "model_mismatch", "runtime_mismatch", "request_mismatch",
         "token_mismatch", "context_exceeded", "busy", "configuration"}
METRICS = """prompt_profile system_prompt_sha256 timestamp runtime_build gateway_arch hardware schema_version stop_type
prompt_tokens completion_tokens tokenized_prompt_tokens prefill_tokens cached_tokens
prefill_rate_source decode_rate_source timings_source wall_clock_source observed_stream_tokens
ttft_ms first_text_ms prefill_ms decode_ms total_latency_ms gateway_elapsed_ms observed_stream_ms
prefill_tokens_per_second decode_tokens_per_second observed_tokens_per_second
gateway_host_cpu_pct gateway_host_used_bytes inference_cpu_pct inference_rss_bytes""".split()


def encode(obj):
    return json.dumps(obj, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(obj):
    return hashlib.sha256(encode(obj)).hexdigest()


WORKLOAD = digest(TASKS)


V2 = "industrial-v2"
RELAXED = "industrial-relaxed"
GROUNDED = "industrial-grounded"
FINAL = "industrial-final"
FROZEN_PHASES = (V2, RELAXED, GROUNDED, FINAL)
RELAXED_SHA = "d716b2faadbc265bba26e33172ae85f3e61c827d78a55f7422131b80bf1e0f65"
PROMPT_SHA = {
    "generic": "2ede4424b6d6eb5d3ddd60f9d868f3238b8a064b26f4ad6b2d84005f48155708",
    "industrial": "00ef8fdf7b29d51e515ad67f39efe85926de3f28aa2ce3847dc0cd37e0732af4",
}
FROZEN_SHA = "e86d671c9d7bd4932096c2504cfeb433fd82e22064e13d913f5d35a7b584f84d"


def runtime(phase):
    if phase in (RELAXED, GROUNDED, FINAL):
        return dict(RUNTIME, threads=2, threads_batch=2, context=2048, context_per_slot=2048,
                    cache_prompt=phase == FINAL)
    return RUNTIME


def workload(phase, folder=None):
    if phase not in FROZEN_PHASES:
        return TASKS
    tasks = json.loads(((folder or HERE) / "industrial-v2.json").read_text())
    if len(tasks) != 24 or len({digest(t["body"]) for t in tasks.values()}) != 24:
        raise ValueError("Expected 24 distinct industrial cases")
    if phase in (RELAXED, GROUNDED, FINAL):
        if digest(tasks) != FROZEN_SHA:
            raise ValueError("Use the original frozen industrial-v2 workload")
        for task in tasks.values():
            task["body"]["max_tokens"] = 64 if task["check"] else 256
    if phase in (GROUNDED, FINAL) and digest(tasks) != RELAXED_SHA:
        raise ValueError("Relaxed workload hash mismatch")
    return tasks


def expected_tokens(task, phase):
    # Verified with both pinned Qwen tokenizers on every frozen ChatML input.
    return task["tokens"] + (207 if phase == GROUNDED else 0)


def scheduled_task(tasks, phase, name):
    # The pilot warm-up is outside the hashed 24-case workload.
    return TASKS["turkey"] if phase == FINAL and name == "turkey" else tasks[name]


def schedule(phase, warmups=None, budget=25, tasks=TASKS):
    if phase in FROZEN_PHASES:
        if tasks is TASKS:
            raise ValueError("Missing frozen workload")
        names, repeats, default = sorted(tasks), 1, 1
    else:
        names, repeats, default = PHASES[phase]
    warmups = default if warmups is None else warmups
    if not (0 <= warmups <= 25 and warmups + repeats * len(names) <= budget <= 25):
        raise ValueError("Phase exceeds request budget (hard maximum 25)")
    if phase == FINAL and warmups != 1:
        raise ValueError("Final validation requires one separate pilot warm-up")
    warm = "turkey" if phase == FINAL else names[0]
    for name in [warm, *names]:
        task = scheduled_task(tasks, phase, name)
        if expected_tokens(task, phase) + task["body"]["max_tokens"] > runtime(phase)["context_per_slot"]:
            raise ValueError("Context exceeded")
    return [("warmup", warm)] * warmups + [("steady", name) for name in names for _ in range(repeats)]


def quality(task, answer):
    check = task["check"]
    if not check:
        return None
    text = answer.strip().rstrip(".").strip().lower()
    ctx = task["body"]["context"]
    if check == "label":
        return text == task["expected"].lower()
    if check == "number":
        from decimal import Decimal
        return bool(re.fullmatch(r"-?\d+(?:\.\d+)?", text)) and Decimal(text) == Decimal(str(task["expected"]))
    if check == "missing":
        return text == "unknown"
    if check == "error":
        return text == ctx["recent_errors"][0].lower()
    expected = ctx["rul_hours"] if check == "rul_hours" else ctx["telemetry"][check]
    return bool(re.fullmatch(r"-?\d+(?:\.\d+)?", text)) and float(text) == expected


class Failure(Exception):
    pass


def check_prompt(event, phase):
    profile = "industrial" if phase == GROUNDED else "generic"
    if phase not in (GROUNDED, FINAL) and "prompt_profile" not in event and "system_prompt_sha256" not in event:
        return  # Archived generic runs predate prompt metadata.
    if event.get("prompt_profile") != profile or event.get("system_prompt_sha256") != PROMPT_SHA[profile]:
        raise Failure("prompt_mismatch")


def check_grounded(profile, location, planned, delay, timeout):
    if (profile not in ("3b", "7b") or location != "dashboard" or planned != 25
            or delay != 3 or timeout != 300):
        raise ValueError("Grounded requires dashboard, 3b or 7b, one warm-up, 3 s delay and 300 s timeout")


def check_final(profile, location, planned, delay, timeout):
    if (profile, location, planned, delay, timeout) != ("3b", "dashboard", 25, 3, 300):
        raise ValueError("Final requires dashboard, 3b, 25 attempts, 3 s delay and 300 s timeout")


def check_cache(event):
    # b11429 reports total input in tokens_evaluated and *new* input in prompt_n.
    cached, new = event.get("cached_tokens"), event.get("prefill_tokens")
    if (event.get("runtime_build") != "b11429-d81235049" or event.get("cache_prompt") is not True
            or event.get("hardware") != "lab-test"):
        raise Failure("runtime_mismatch")
    if (type(cached) is not int or type(new) is not int or cached < 0 or new < 1
            or cached + new != event["prompt_tokens"]
            or event.get("observed_stream_tokens") != event["completion_tokens"]):
        raise Failure("cache_evidence_invalid")
    for key, count in (("prefill", new), ("decode", event["completion_tokens"]-1)):
        if not count:
            continue
        ms, rate = event.get(key+"_ms"), event.get(key+"_tokens_per_second")
        if (event.get(key+"_rate_source") not in ("runtime", "derived_runtime")
                or any(type(v) not in (float, int) or not math.isfinite(v) or v <= 0 for v in (ms, rate))
                or not math.isclose(ms * rate / 1000, count, rel_tol=1e-5)):
            raise Failure("cache_evidence_invalid")


def validate(event, task, profile, phase=None):
    check_prompt(event, phase)
    if phase == GROUNDED and event.get("status") == "completed":
        if event.get("runtime_build") != "b11429-d81235049" or event.get("cached_tokens") != 0:
            raise Failure("runtime_mismatch")
        if (event.get("prefill_tokens") != expected_tokens(task, phase)
                or not all(isinstance(event.get(k), (float, int)) and math.isfinite(event[k]) and event[k] > 0
                           for k in ("prefill_ms", "prefill_tokens_per_second"))):
            raise Failure("invalid_metrics")
    if any(event.get(k) != v for k, v in PROFILES[profile].items()):
        raise Failure("model_mismatch")
    if any(event.get(k) != v for k, v in runtime(phase).items()):
        raise Failure("runtime_mismatch")
    for key in ("temperature", "seed", "top_p", "max_tokens"):
        if event.get(key) != task["body"][key]:
            raise Failure("request_mismatch")
    if event.get("status") not in ("completed", "failed", "cancelled"):
        raise Failure("invalid_metrics")
    if event["status"] != "completed":
        return
    if not re.fullmatch(r"b11429-[\w.-]+", str(event.get("runtime_build"))):
        raise Failure("runtime_mismatch")
    if phase != FINAL and event.get("cached_tokens") not in (None, 0):
        raise Failure("runtime_mismatch")
    if (event.get("prompt_tokens") != expected_tokens(task, phase) or
            event.get("tokenized_prompt_tokens") != expected_tokens(task, phase) or
            type(event.get("completion_tokens")) is not int or
            not 1 <= event["completion_tokens"] <= task["body"]["max_tokens"]):
        raise Failure("token_mismatch")
    if phase == FINAL:
        check_cache(event)
    for k in ("ttft_ms", "total_latency_ms", "gateway_elapsed_ms"):
        v = event.get(k)
        if type(v) not in (int, float) or not math.isfinite(v) or v < 0:
            raise Failure("invalid_metrics")
    if not event["ttft_ms"] <= event["total_latency_ms"] <= event["gateway_elapsed_ms"]:
        raise Failure("invalid_metrics")


async def receive(client, row, task, seen, elapsed):
    body = task["body"]
    parts = []
    terminal = None
    async with client.stream("POST", "/generate", content=encode(body),
                             headers={"Content-Type": "application/json", "Accept": "text/event-stream"}) as r:
        row.update(http_status=r.status_code, client_headers_ms=elapsed())
        if r.status_code != 200:
            raise Failure({401: "authorization", 403: "authorization", 429: "busy",
                           404: "configuration", 422: "configuration", 504: "timeout"}.get(
                               r.status_code, "http_error"))
        if r.headers.get("content-type", "").split(";")[0].strip() != "text/event-stream":
            raise Failure("invalid_stream")
        async for name, data in events(r):
            if terminal is not None:
                raise Failure("invalid_stream")
            if name == "metadata":
                rid = data.get("request_id")
                if ("request_id" in row or not isinstance(rid, str) or
                        not re.fullmatch(r"[a-zA-Z0-9_-]{1,96}", rid) or rid in seen):
                    raise Failure("request_mismatch")
                check_prompt(data, row["experiment"])
                row.update({k: data[k] for k in ("prompt_profile", "system_prompt_sha256") if k in data})
                seen.add(rid)
                row.update(request_id=rid, client_metadata_ms=elapsed())
                if data.get("model") != PROFILES[row["profile"]]["model"]:
                    raise Failure("model_mismatch")
                if data.get("supplied_context") != body.get("context") or data.get("output") != "model_generated":
                    raise Failure("request_mismatch")
            elif "request_id" not in row:
                raise Failure("invalid_stream")
            elif name == "generated" and isinstance(data.get("text"), str):
                if data["text"]:
                    now = elapsed()
                    row.setdefault("client_first_text_ms", now)
                    row["client_last_text_ms"] = now
                    parts.append(data["text"])
                    if len(parts) > 256 or sum(map(len, parts)) > 16384:
                        raise Failure("invalid_stream")
                    if row["experiment"] == FINAL:
                        row["answer"] = row.get("answer", "") + data["text"]
            elif name == "metrics":
                if data.get("request_id") != row["request_id"]:
                    raise Failure("request_mismatch")
                row["client_total_ms"] = elapsed()
                if row["experiment"] == FINAL:
                    # Keep diagnostic evidence even when the runtime counters fail validation.
                    row.update({k: data[k] for k in METRICS if k in data})
                validate(data, task, row["profile"], row["experiment"])
                terminal = data
            else:
                raise Failure("invalid_stream")
    if terminal is None:
        raise Failure("incomplete_stream")
    row.update({k: terminal[k] for k in METRICS if k in terminal})
    row.update(PROFILES[row["profile"]], **runtime(row["experiment"]), stream_complete=True)
    if terminal["status"] != "completed":
        error = terminal.get("error")
        row.update(status=terminal["status"], error=error if error in FATAL | {
            "timeout", "connection_error", "invalid_response", "incomplete_stream",
            "client_disconnected", "truncated", "internal_error"} else "backend_error")
        return
    if not parts:
        raise Failure("empty_response")
    if row["experiment"] in FROZEN_PHASES:
        row["answer"] = "".join(parts)
    row.update(status="completed", error=None, quality_pass=quality(task, "".join(parts)),
               client_stream_ms=row["client_last_text_ms"] - row["client_first_text_ms"])


async def run(client, path, phase, location, profile, *, budget=25, warmups=None, delay=3, timeout=190):
    tasks = workload(phase)
    workload_hash = digest(tasks)
    plan = schedule(phase, warmups, budget, tasks)
    if not (0.1 <= delay <= 300 and 1 <= timeout <= 300):
        raise ValueError("Invalid delay or timeout")
    if phase == GROUNDED:
        check_grounded(profile, location, len(plan), delay, timeout)
    if phase == FINAL:
        check_final(profile, location, len(plan), delay, timeout)
    run_id = uuid.uuid4().hex
    seen = set()
    build = None
    failures = 0
    with path.open("x") as out:
        for i, (stage, name) in enumerate(plan):
            if i:
                await asyncio.sleep(delay)
            task = scheduled_task(tasks, phase, name)
            body = task["body"]
            row = dict(run_id=run_id, attempt_id=uuid.uuid4().hex, index=i, planned=len(plan),
                       experiment=phase, phase=stage, case=name, location=location, profile=profile,
                       workload_sha256=workload_hash, request_sha256=digest(body), target=expected_tokens(task, phase),
                       delay_s=delay, timeout_s=timeout, started_unix=time.time(), stream_complete=False,
                       status="failed", error=None, **{k: body[k] for k in ("max_tokens","temperature","top_p","seed")})
            start = time.perf_counter()
            try:
                await asyncio.wait_for(receive(client, row, task, seen,
                                               lambda: (time.perf_counter()-start)*1000), timeout)
                if row["status"] == "completed":
                    build = build or row["runtime_build"]
                    if row["runtime_build"] != build:
                        row.update(status="failed", error="runtime_mismatch")
            except Failure as exc:
                row["error"] = str(exc)
            except (asyncio.TimeoutError, httpx.TimeoutException):
                row["error"] = "timeout"
            except httpx.RemoteProtocolError:
                row["error"] = "incomplete_stream"
            except httpx.HTTPError:
                row["error"] = "transport"
            except (ValueError, TypeError, KeyError):
                row["error"] = "invalid_stream"
            except asyncio.CancelledError:
                row.update(status="cancelled", error="interrupted")
                raise
            finally:
                row["wave_s"] = time.perf_counter()-start
                out.write(encode(row).decode() + "\n")
                out.flush()
                os.fsync(out.fileno())
            failures = 0 if row["status"] == "completed" else failures + 1
            print(i+1, "/", len(plan), name, row["status"], row["error"] or "", flush=True)
            if phase == FINAL:
                print("cached / newly processed:", row.get("cached_tokens"), row.get("prefill_tokens"), flush=True)
                if row["status"] != "completed":
                    return False  # disrupted cache history, never retry
                if stage == "warmup" and row["cached_tokens"] != 0:
                    print("Unexpected reuse on warm-up. Check exclusive access and fresh runtime.", flush=True)
                    return False
            if row["error"] in FATAL or failures >= 2:
                return False
    return True


def gateway(location, timeout, transport=None):
    origin = ("http://127.0.0.1:18080" if location == "gateway"
              else os.getenv("LLM_GATEWAY_URL", "").rstrip("/"))
    key = os.getenv("LLM_API_KEY", "")
    if not re.fullmatch(r"https?://[a-zA-Z0-9.-]+(:\d{1,5})?", origin) or not re.fullmatch(r"[!-~]+", key):
        raise ValueError("Invalid gateway configuration")
    return httpx.AsyncClient(base_url=origin, trust_env=False, follow_redirects=False,
                             headers={"Authorization": "Bearer " + key}, timeout=timeout, transport=transport)


async def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("location", choices=["gateway", "dashboard"])
    parser.add_argument("phase", choices=[*PHASES, *FROZEN_PHASES])
    parser.add_argument("output", type=Path)
    parser.add_argument("--profile", choices=PROFILES, default="0.5b")
    parser.add_argument("--warmups", type=int)
    parser.add_argument("--budget", type=int, default=25)
    parser.add_argument("--delay", type=float, default=3)
    parser.add_argument("--timeout", type=float, default=190)
    args = parser.parse_args()
    os.umask(0o077)
    async with gateway(args.location, args.timeout) as client:
        if not await run(client, args.output, args.phase, args.location, args.profile,
                         budget=args.budget, warmups=args.warmups, delay=args.delay, timeout=args.timeout):
            raise SystemExit("Block stopped early. Preserve the partial file.")


if __name__ == "__main__":
    try:
        asyncio.run(main())
    except (OSError, ValueError, httpx.HTTPError):
        raise SystemExit("Check gateway environment, budget and output path. Use a new file for each block.")
