"""Prepare terminal paste blocks and verify bounded result captures locally."""
import argparse
import base64
import csv
import gzip
import hashlib
import io
import json
import re
import textwrap
from pathlib import Path

from .remote import (FINAL, FROZEN_PHASES, GROUNDED, PROFILES, check_final, check_grounded,
                     digest, expected_tokens, quality, schedule, scheduled_task, validate, workload)

ROOT = Path(__file__).resolve().parents[2]
LIMIT = 512 * 1024
CSV_LIMIT = 1024 * 1024  # 3,600 full cgroup v2 samples can exceed 512 KiB.
EXPORT = """#!/bin/sh
set -eu
case "$1" in *.jsonl) limit=524288;; *.csv) limit=1048576;; *) exit 2;; esac
size=$(wc -c < "$1")
[ "$size" -gt 0 ] && [ "$size" -le "$limit" ] || exit 2
hash=$(sha256sum < "$1")
echo "BEGIN-LLM ${hash%% *}"
gzip -c < "$1" | base64
echo "END-LLM"
"""


def bundle(kind, frozen=None):
    files = {"export.sh": EXPORT.encode()}
    if kind == "sampler":
        files["resources.sh"] = (ROOT / "benchmarks/llm/resources.sh").read_bytes()
    else:
        for name in ("remote.py", "industrial-v1.json"):
            files[name] = (ROOT / "benchmarks/llm" / name).read_bytes()
        if frozen:
            files["industrial-v2.json"] = frozen.read_bytes()
        files["profiles.tsv"] = (ROOT / "llm/profiles.tsv").read_bytes()
        files["llm/stream.py"] = (ROOT / "llm/stream.py").read_bytes()
        files["llm/__init__.py"] = b""
    lines = ['bench=$(mktemp -d) && (', 'set -eu', 'cd "$bench"', 'umask 077',
             'for tool in base64 gzip sha256sum wc; do command -v "$tool" >/dev/null || exit 1; done',
             'mkdir llm']
    for name, data in files.items():
        payload = base64.b64encode(gzip.compress(data, mtime=0)).decode()
        lines.extend([f"base64 -d <<'DATA' | gzip -dc > {name}",
                      *textwrap.wrap(payload, 64), "DATA",
                      f'echo "{hashlib.sha256(data).hexdigest()}  {name}" | sha256sum -c -'])
    lines += ['echo "Verified files in $bench"', ') && cd "$bench"']
    return "\n".join(lines)


def unpack(capture, limit=LIMIT):
    if len(capture) > limit*2:
        raise ValueError("Capture too large")
    match = re.fullmatch(rb'BEGIN-LLM\s+([0-9a-f]{64})\s+([A-Za-z0-9+/=\s]+)END-LLM', capture.strip())
    if not match:
        raise ValueError("Copy one complete marked block only")
    zipped = base64.b64decode(b"".join(match[2].split()), validate=True)
    with gzip.GzipFile(fileobj=io.BytesIO(zipped)) as stream:
        raw = stream.read(limit+1)
    if not raw or len(raw) > limit or hashlib.sha256(raw).hexdigest().encode() != match[1]:
        raise ValueError("Invalid result size or checksum")
    return raw


def requests(raw, folder=None):
    rows = [json.loads(line) for line in raw.splitlines()]
    if not 1 <= len(rows) <= 25:
        raise ValueError("Bad request count")
    first = rows[0]
    phase = first["experiment"]
    tasks = workload(phase, folder)
    warmups = 1 if phase == FINAL else first["planned"] - len(schedule(phase, 0, tasks=tasks))
    plan = schedule(phase, warmups, tasks=tasks)
    ids = set()
    for i, r in enumerate(rows):
        if i >= len(plan) or (r["phase"], r["case"]) != plan[i]:
            raise ValueError("Invalid request order")
        task = scheduled_task(tasks, phase, r["case"])
        if (r["profile"] not in PROFILES or r["location"] not in ("gateway","dashboard")
                or any(r[k] != first[k] for k in ("profile","location","run_id","experiment","planned"))
                or r["index"] != i
                or r["status"] not in ("completed","failed","cancelled")
                or r["workload_sha256"] != digest(tasks) or r["request_sha256"] != digest(task["body"])
                or r["attempt_id"] in ids or r["wave_s"] <= 0):
            raise ValueError("Invalid schedule, identity or workload")
        if phase in (GROUNDED, FINAL):
            check = check_final if phase == FINAL else check_grounded
            check(r["profile"], r["location"], r["planned"], r["delay_s"], r["timeout_s"])
            if r["target"] != expected_tokens(task, phase):
                raise ValueError("Industrial token target mismatch")
        ids.add(r["attempt_id"])
        if r["status"] == "completed":
            if not r["stream_complete"] or not r["request_id"] or r["request_id"] in ids:
                raise ValueError("Missing or duplicate request ID")
            ids.add(r["request_id"])
            if phase in FROZEN_PHASES and (not r.get("answer") or
                                quality(task, r["answer"]) != r["quality_pass"]):
                raise ValueError("Missing answer or incorrect score")
            validate(r, task, r["profile"], phase)
    return rows


def verified_raw(path):
    """Check the terminal capture, or an exact archived file in a public checkout."""
    folder = path.parent.parent
    stem = "" if path.stem == "pilot05b" else path.stem + "-"
    is_csv = path.suffix == ".csv"
    raw = path.read_bytes()
    for name in ("sampler" if is_csv else "client", path.suffix[1:]):
        archive = folder / (stem + name + ".capture")
        if archive.exists():
            if unpack(archive.read_bytes(), CSV_LIMIT if is_csv else LIMIT) != raw:
                raise ValueError(f"Capture mismatch {path}")
            return raw
    relative = path.resolve().relative_to(ROOT).as_posix()
    entry = f"{hashlib.sha256(raw).hexdigest()}  {relative}"
    if entry not in (ROOT / "docs/evaluation/SHA256SUMS").read_text().splitlines():
        raise ValueError(f"No capture or matching archived checksum for {path}")
    return raw


def resources(raw):
    reader = csv.DictReader(io.StringIO(raw.decode()))
    keys = ("uptime_s usage_usec nr_throttled throttled_usec container_bytes limit_bytes "
            "lifetime_peak_bytes oom oom_kill swap_bytes rss_bytes process_usec").split()
    extra = ("unix_ns pid start_ticks clock_ticks_hz scope_verified rss_anon_kib rss_file_kib "
             "rss_shmem_kib cgroup_anon_bytes cgroup_file_bytes stage").split()
    if reader.fieldnames == keys + extra:
        keys += extra
    elif reader.fieldnames != keys:
        raise ValueError("Unexpected sampler header")
    rows = []
    for sample in reader:
        if len(sample) != len(keys):
            raise ValueError("Invalid resource row")
        row = {}
        for key in keys:
            v = sample[key]
            if v == "" or (v == "max" and key == "limit_bytes"):
                row[key] = v or None
            elif v and re.fullmatch(r"[0-9]+(?:\.[0-9]+)?", v):
                row[key] = int(v) if key == "unix_ns" else float(v)
            else:
                raise ValueError("Invalid resource value")
        row["elapsed_s"] = row["uptime_s"] - (rows[0] if rows else row)["uptime_s"]
        row["cpu_pct"] = row["process_cpu_pct"] = None
        if rows:
            prev = rows[-1]
            dt = row["uptime_s"] - prev["uptime_s"]
            if dt <= 0:
                raise ValueError("Invalid resource time")
            for counter, rate in (("usage_usec","cpu_pct"),("process_usec","process_cpu_pct")):
                if None in (prev[counter],row[counter]):
                    continue
                delta = row[counter] - prev[counter]
                if delta < 0:
                    raise ValueError("CPU counter reset")
                row[rate] = delta / (10000 * dt)
        rows.append(row)
    if not 1 <= len(rows) <= (3600 if "stage" in keys else 1800):
        raise ValueError("Invalid sample count")
    return rows


def restore(capture, target):
    limit = CSV_LIMIT if target.suffix == ".csv" else LIMIT
    if capture.stat().st_size > limit*2:
        raise ValueError("Oversized capture")
    raw = unpack(capture.read_bytes(), limit)
    parser = {".jsonl": requests, ".csv": resources}[target.suffix]
    rows = parser(raw, target.parent.parent) if parser is requests else parser(raw)
    target.parent.mkdir(parents=True, exist_ok=True)
    with target.open("xb") as f:
        f.write(raw)
    print(target, len(rows), "records", "INCOMPLETE" if len(rows) != rows[0].get("planned", len(rows)) else "")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=["client", "sampler", "import"])
    parser.add_argument("files", nargs="*", type=Path)
    args = parser.parse_args()
    if args.action == "import":
        if len(args.files) != 2:
            parser.error("Specify capture and destination .jsonl or .csv")
        restore(*args.files)
    else:
        print(bundle(args.action))
