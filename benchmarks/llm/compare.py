"""Paired Q4_K_M CPU suite. One owned loopback server at a time."""
import argparse
import asyncio
import csv
import hashlib
import json
import re
import shlex
import statistics
import sys
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

import httpx
import psutil

from llm.gateway.config import BUILD, PROFILES, Settings
from llm.local import local_stack
from .benchmark import Case, hardware, prompt_for, sample

RESULTS = Path("benchmarks/results/llm")
INTERVAL = 0.025


@dataclass(frozen=True)
class Run:
    case: Case
    repeats: int
    launch: int = 1
    reuse: bool = False


def plan(primary=20, secondary=5, cpus=8):
    def case(name, **overrides):
        defaults = {"threads": 4, "context": 4096}
        return Case(name, **{**defaults, **overrides})

    # Share the primary baseline across the one-variable comparisons.
    for idx in range(3):
        yield Run(case("baseline"), primary // 3 + (idx < primary % 3), idx + 1)
    for tokens in (512, 1024, 2048):
        yield Run(case(f"prompt-{tokens}", target=tokens), secondary)
    for limit in (128, 256):
        yield Run(case(f"output-{limit}", limit=limit), secondary)
    for threads in (1, 2, 8):
        if threads <= cpus:
            yield Run(case(f"threads-{threads}", threads=threads), secondary)
    for context in (2048, 8192):
        yield Run(case(f"context-{context}", context=context), secondary)
    for n in (1, 2, 4):
        yield Run(case(f"concurrent-{n}", concurrency=n, slots=4, context=8192), secondary)
    for mode in ("fresh", "reuse"):
        yield Run(case(f"prefix-{mode}", target=512), secondary, reuse=mode == "reuse")


def load_time(log):
    """Difference of b11429's native m.ss.mmm.uuu startup timestamps."""
    start = None
    for line in log.splitlines():
        match = re.match(r"^(\d+)\.(\d+)\.(\d+)\.(\d+)\s", line)
        if not match:
            continue
        minutes, seconds, ms, us = map(int, match.groups())
        t = ((minutes * 60 + seconds) * 1000 + ms) * 1000 + us
        if "load_model: loading model " in line:
            start = t
        if "llama_server: model loaded" in line and start is not None and t >= start:
            return (t - start) / 1000
    return None


async def measured_wave(stack, req, case):
    # One sampler for the inference PID, including overlapping requests.
    rss = []

    async def monitor():
        try:
            process = psutil.Process(stack.config.pid)
            while True:
                rss.append(process.memory_info().rss)
                await asyncio.sleep(INTERVAL)
        except (psutil.Error, OSError, NotImplementedError):
            return

    sampler = asyncio.create_task(monitor())
    start = time.perf_counter()
    try:
        events = await asyncio.gather(*(sample(stack, req, case) for _ in range(case.concurrency)))
        elapsed = time.perf_counter() - start
    finally:
        sampler.cancel()
        await asyncio.gather(sampler, return_exceptions=True)
    return events, dict(wave_s=elapsed, wave_rss_samples=len(rss),
                        wave_rss_mean_bytes=statistics.mean(rss) if rss else None,
                        wave_rss_peak_bytes=max(rss, default=None))


def save_table(folder, name, rows):
    (folder / (name + ".json")).write_text(json.dumps(rows, indent=2, allow_nan=False) + "\n")
    with (folder / (name + ".csv")).open("w", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=sorted({k for r in rows for k in r}))
        writer.writeheader()
        writer.writerows(rows)


async def run_case(folder, profile, run, warmups, rows, hashes):
    case = run.case
    key = f"{profile}-{case.experiment}-{run.launch}"
    cfg = Settings.for_profile(profile, context=case.context, threads=case.threads,
                               slots=case.slots, cache_prompt=run.reuse, metrics=folder / "events.jsonl")
    print(key, flush=True)
    logfile = folder / (key + ".log")
    with logfile.open("w") as log:
        async with local_stack(cfg, PROFILES[profile].path, log=log) as stack:
            load_ms = load_time(logfile.read_text())
            meta = dict(profile=profile, experiment=case.experiment, launch=run.launch,
                        concurrency=case.concurrency, target=case.target,
                        startup_ms=stack.startup_ms, model_load_ms=load_ms,
                        timeout_s=cfg.timeout, rss_interval_ms=INTERVAL * 1000)
            prefix = case.experiment.startswith("prefix-")
            sequence = 0
            for phase, waves in (("first", 1), ("warmup", warmups), ("steady", run.repeats)):
                for wave in range(waves):
                    # A varying last identifier leaves a long common prefix but never
                    # repeats the entire prompt. Both cache policies see identical inputs.
                    suffix = f" sample {sequence:04d}" if prefix else ""
                    req = await prompt_for(stack.backend, case, suffix)
                    digest = hashlib.sha256(req.model_dump_json().encode()).hexdigest()
                    identity = (case.target, case.limit, suffix)
                    if hashes.setdefault(identity, digest) != digest:
                        raise ValueError("Rendered input request differs between paired cases")
                    events, stats = await measured_wave(stack, req, case)
                    for i, event in enumerate(events):
                        row = dict(**meta, **stats, phase=phase, wave=wave, lane=i,
                                   prompt_sha256=digest, **event)
                        rows.append(row)
                    with (folder / "waves.jsonl").open("a") as out:
                        for row in rows[-len(events):]:
                            out.write(json.dumps(row, allow_nan=False) + "\n")
                    sequence += 1


def options():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--primary", type=int, default=20)
    parser.add_argument("--secondary", type=int, default=5)
    parser.add_argument("--warmups", type=int, default=1)
    args = parser.parse_args()
    if args.primary < 20 or args.secondary < 2 or args.warmups < 1:
        parser.error("Need 20 primary, 2 secondary and 1 warmup wave at minimum")
    return args


async def main():
    args = options()
    host = hardware()
    paired = {key: PROFILES[key] for key in ("0.5b", "3b")}
    for p in paired.values():
        if not p.path.is_file():
            raise SystemExit(f"Missing {p.path}. Download both profiles before comparing.")
    if not host["logical_cpus"] or host["logical_cpus"] < 4:
        raise SystemExit("The shared baseline needs four logical CPUs.")
    started = datetime.now(timezone.utc)
    folder = RESULTS / (started.strftime("%Y%m%dT%H%M%SZ") + "-paired-" + uuid4().hex[:8])
    folder.mkdir(parents=True)
    print(folder, flush=True)
    rows, hashes = [], {}
    runs = list(plan(args.primary, args.secondary, host["logical_cpus"]))
    info = dict(host=host, settings=vars(args), runtime=BUILD, started=started.isoformat(),
                command="python -m benchmarks.llm.compare " + shlex.join(sys.argv[1:]),
                profiles={name: vars(p) for name, p in paired.items()},
                planned_launches=len(runs) * len(paired), completed_launches=0,
                skipped=[] if host["logical_cpus"] >= 8 else ["threads-8"], failures=[])
    for index, run in enumerate(runs):
        # Alternate order for consecutive cases. The previous child is reaped by
        # local_stack before another can start, even if a request failed.
        for name in list(paired)[::1 if index % 2 == 0 else -1]:
            try:
                await run_case(folder, name, run, args.warmups, rows, hashes)
                info["completed_launches"] += 1
            except (RuntimeError, OSError, ValueError, httpx.HTTPError) as exc:
                info["failures"].append(dict(profile=name, experiment=run.case.experiment,
                                             launch=run.launch, error=type(exc).__name__))
                print("INCOMPLETE", name, run.case.experiment, type(exc).__name__, flush=True)
            finally:
                info["last_update"] = datetime.now(timezone.utc).isoformat()
                (folder / "run.json").write_text(json.dumps(info, indent=2))
                save_table(folder, "requests", rows)
    if rows:
        from .report import render
        render(folder)
    if info["failures"] or any(r["status"] != "completed" for r in rows):
        raise SystemExit(1)


if __name__ == "__main__":
    asyncio.run(main())
