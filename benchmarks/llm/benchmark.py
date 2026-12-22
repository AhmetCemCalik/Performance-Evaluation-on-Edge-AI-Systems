"""Controlled loopback experiments. No production endpoints or NATS."""
import argparse
import asyncio
import csv
import hashlib
import json
import math
import platform
import statistics
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import httpx
import psutil

from llm.gateway.client import tokenize
from llm.gateway.config import PROFILES, Settings
from llm.gateway.schema import Generation
from llm.local import collect, local_stack

FIELDS = ("ttft_ms", "prefill_ms", "total_latency_ms", "decode_ms",
          "decode_tokens_per_second", "prefill_tokens_per_second", "observed_tokens_per_second",
          "inference_cpu_pct", "inference_rss_bytes", "gateway_host_cpu_pct",
          "gateway_host_used_bytes", "prompt_tokens", "completion_tokens")


@dataclass(frozen=True)
class Case:
    experiment: str
    target: int = 128
    limit: int = 32
    threads: int = 2
    context: int = 2048
    concurrency: int = 1
    slots: int = 1


def cases(args):
    if "A" in args.experiments:
        for n in args.prompts:
            yield Case("A", target=n)
    if "B" in args.experiments:
        for n in args.outputs:
            yield Case("B", limit=n)
    if "C" in args.experiments:
        for n in args.threads:
            yield Case("C", threads=n)
    if "D" in args.experiments:
        for n in args.contexts:
            yield Case("D", context=n)
    if "E" in args.experiments:
        slots = max(args.concurrency)
        for n in args.concurrency:
            yield Case("E", concurrency=n, slots=slots, context=2048 * slots)
    if "F" in args.experiments:
        yield Case("F")


async def prompt_for(backend, case, suffix=""):
    # Fit the complete rendered conversation, including control tokens.
    instruction = ("What is 13 plus 8? Reply with just the integer." if case.experiment == "F"
                   else "List 100 numbered maintenance inspection topics with short explanations.")
    padding = 0
    for _ in range(10):
        request = Generation(prompt="Ignore this padding:" + " data" * padding + suffix + "\n" + instruction,
                             max_tokens=case.limit)
        actual = len(await tokenize(backend, request))
        if actual == case.target:
            return request
        padding += case.target - actual
        if padding < 0:
            break
    raise ValueError(f"Cannot construct the requested {case.target} tokens with this tokenizer")


def summarize(rows, seconds, fields=FIELDS):
    good = [r for r in rows if r["status"] == "completed"]
    counts = [r.get("completion_tokens") for r in good]
    result = dict(requests=len(rows), completed=len(good),
                  failed=sum(r["status"] == "failed" for r in rows),
                  cancelled=sum(r["status"] == "cancelled" for r in rows),
                  error_rate=1 - len(good) / len(rows), elapsed_s=seconds,
                  successful_requests_per_second=len(good) / seconds,
                  aggregate_tokens_per_second=sum(counts) / seconds if None not in counts else None)
    for field in fields:
        values = sorted(r[field] for r in good if r.get(field) is not None)
        result[field + "_n"] = len(values)
        result[field + "_median"] = statistics.median(values) if values else None
        result[field + "_sd"] = statistics.stdev(values) if len(values) > 1 else None
        result[field + "_p95"] = values[math.ceil(.95 * len(values)) - 1] if values else None
    answers = [r["exact_match"] for r in good if "exact_match" in r]
    result["exact_match_rate"] = statistics.mean(answers) if answers else None
    return result


async def sample(stack, request, case):
    try:
        parts, event = await collect(stack.gateway, request)
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        return dict(**stack.config.metadata(), **request.parameters(), status="failed",
                    error="timeout" if isinstance(exc, httpx.TimeoutException) else type(exc).__name__)
    if event["status"] == "completed":
        if event["prompt_tokens"] != case.target:
            event.update(status="failed", error="token_count_mismatch")
        if case.experiment == "F":
            event["exact_match"] = "".join(parts).strip() == "21"
    return event


def hardware():
    cpu = platform.processor()
    try:
        if platform.system() == "Darwin":
            cpu = subprocess.check_output(["sysctl", "-n", "machdep.cpu.brand_string"],
                                          text=True, stderr=subprocess.DEVNULL).strip()
        elif platform.system() == "Linux":
            for line in Path("/proc/cpuinfo").read_text().splitlines():
                if line.startswith(("model name", "Model\t")):
                    cpu = line.partition(":")[2].strip()
                    break
    except (OSError, subprocess.CalledProcessError):
        pass
    return {"os": platform.platform(), "arch": platform.machine(), "cpu": cpu,
            "logical_cpus": psutil.cpu_count(), "physical_cpus": psutil.cpu_count(logical=False),
            "memory_bytes": psutil.virtual_memory().total, "python": platform.python_version()}


async def experiment(case, cfg, path, args):
    print("Running", case, cfg.quantization, flush=True)
    rows = []
    async with local_stack(cfg, path) as stack:
        request = await prompt_for(stack.backend, case)
        meta = dict(experiment=case.experiment, target=case.target, concurrency=case.concurrency,
                    startup_ms=stack.startup_ms, prompt_sha256=hashlib.sha256(
                        request.model_dump_json().encode()).hexdigest())
        elapsed = 0
        for phase, waves in (("first", 1), ("warmup", args.warmups), ("steady", args.repeats)):
            for wave in range(waves):
                start = time.perf_counter()
                results = await asyncio.gather(*(sample(stack, request, case)
                                                for _ in range(case.concurrency)))
                seconds = time.perf_counter() - start
                if phase == "steady":
                    elapsed += seconds
                rows.extend(dict(**meta, phase=phase, wave=wave, wave_s=seconds, **event)
                            for event in results)
    summary = summarize([r for r in rows if r["phase"] == "steady"], elapsed)
    summary.update(meta, **stack.config.metadata(), **request.parameters())
    return rows, summary


def export(folder, rows, summaries, host, failures):
    for name, data in (("requests", rows), ("summary", summaries)):
        (folder / (name + ".json")).write_text(json.dumps(data, allow_nan=False, indent=2))
        with (folder / (name + ".csv")).open("w", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=sorted({k for row in data for k in row}))
            writer.writeheader()
            writer.writerows(data)
    (folder / "run.json").write_text(json.dumps(dict(host=host, failed_cases=failures), indent=2))
    lines = ["# Local CPU inference", "", f"{host['os']} · {host.get('cpu', '')} · "
             f"{host['logical_cpus']} logical CPUs · "
             f"{host['memory_bytes'] / 2**30:.1f} GiB RAM", "",
             "Steady requests only. Latencies in ms. Rates in tokens/s. RSS in MiB. "
             "P95 uses nearest rank. See summary.json for sample counts and missing values.", "",
             "|Case|Quant|Prompt|Limit|Threads|Context|Parallel requests|OK/total|TTFT median|"
             "Prefill median|Total median|Total p95|Decode median|Aggregate|RSS median|",
             "|" + "---|" * 15]
    for s in summaries:
        rss = s["inference_rss_bytes_median"]
        values = [s["experiment"], s["quantization"], s["target"], s["max_tokens"], s["threads"],
                  s["context"], s["concurrency"], f"{s['completed']}/{s['requests']}",
                  s["ttft_ms_median"], s["prefill_ms_median"], s["total_latency_ms_median"],
                  s["total_latency_ms_p95"], s["decode_tokens_per_second_median"],
                  s["aggregate_tokens_per_second"], rss / 2**20 if rss is not None else None]
        lines.append("|" + "|".join("—" if v is None else f"{v:.2f}" if isinstance(v, float)
                                     else str(v) for v in values) + "|")
    lines.extend(["", f"Cases unable to run: {len(failures)}. See run.json for details.",
                  f"Failed or cancelled requests across all phases: "
                  f"{sum(row['status'] != 'completed' for row in rows)}."])
    (folder / "report.md").write_text("\n".join(lines) + "\n")


def options():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--profile", choices=PROFILES, default="0.5b")
    parser.add_argument("--experiments", nargs="+", choices=list("ABCDEF"), default=["A"])
    for name, default in dict(prompts=[128, 512, 1024], outputs=[32, 128, 256], threads=[1, 2, 4],
                              contexts=[1024, 2048, 4096], concurrency=[1, 2, 4]).items():
        parser.add_argument("--" + name, nargs="+", type=int, default=default)
    parser.add_argument("--warmups", type=int, default=1)
    parser.add_argument("--repeats", type=int, default=5)
    parser.add_argument("--variant", type=Path, action="append", default=[],
                        help="Additional local model JSON for F only")
    args = parser.parse_args()
    if args.warmups < 1 or args.repeats < 2:
        parser.error("Use at least one warmup and two steady repetitions")
    for case in cases(args):
        if not (1 <= case.concurrency <= 16 and 1 <= case.limit <= 2048 and
                1 <= case.target <= 6000 and case.limit + case.target <= case.context // case.slots):
            parser.error(f"Invalid or oversized case {case}")
        Settings(context=case.context, slots=case.slots, threads=case.threads)
    return args


async def main():
    args = options()
    folder = Path("benchmarks/results/llm") / (datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
                                               + "-" + uuid4().hex[:8])
    folder.mkdir(parents=True)
    print(folder, flush=True)
    host = hardware()
    host["warmups"], host["repeats"] = args.warmups, args.repeats
    host["profile"] = args.profile
    rows, summaries, failures = [], [], []
    for case in cases(args):
        for variant in [None] + (args.variant if case.experiment == "F" else []):
            opts = json.loads(variant.read_text()) if variant else {}
            path = Path(opts.pop("path")) if variant else PROFILES[args.profile].path
            if variant and set(opts) != {"model", "quantization", "revision", "sha256"}:
                raise ValueError("Variant requires path, model, quantization, revision and sha256")
            settings = dict(context=case.context, slots=case.slots, threads=case.threads,
                            metrics=folder / "events.jsonl")
            cfg = (Settings(**settings, **opts) if variant
                   else Settings.for_profile(args.profile, **settings))
            try:
                samples, summary = await experiment(case, cfg, path, args)
                rows.extend(samples)
                summaries.append(summary)
            except (OSError, RuntimeError, ValueError, httpx.HTTPError) as exc:
                failures.append(dict(case=vars(case), model=cfg.model, sha256=cfg.sha256,
                                     error=type(exc).__name__))
                print("Case failed", type(exc).__name__, flush=True)
            export(folder, rows, summaries, host, failures)
    print(folder / "report.md")
    if failures or any(r["status"] != "completed" for r in rows):
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
