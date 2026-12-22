"""Prepare or publish the single cached 3B validation. No network or inference."""
import argparse
import json
import math
import os
from collections import Counter
from statistics import median

from llm.gateway.prompts import identity
from .. import datasance, relaxed, remote, transfer
from . import ROOT
from .source import capture
from .style import BLUE, INK, MODELS, MUTED, QUALITY, Page
from .tables import table

RUN = relaxed.FOLDER.with_name("datasance-industrial-final")
OUT = ROOT.with_name("final-validation")
BLOCK = "final3b"


def prepare(folder=RUN, out=OUT):
    remote.check_prompt(identity("generic"), remote.FINAL)
    tasks = remote.workload(remote.FINAL, relaxed.FOLDER)
    plan = remote.schedule(remote.FINAL, tasks=tasks)
    folder.mkdir(parents=True, exist_ok=True)
    frozen = folder / "industrial-v2.json"
    if not frozen.exists():
        frozen.write_bytes((relaxed.FOLDER / frozen.name).read_bytes())
    if remote.workload(remote.FINAL, folder) != tasks:
        raise ValueError("Different frozen workload")
    for kind in ("client", "sampler"):
        path = folder / (kind + ".paste")
        payload = transfer.bundle(kind, frozen) + "\n"
        if not path.exists() or path.read_text() != payload:
            if (folder / "raw").exists() or any(folder.glob("*.capture")):
                raise ValueError(f"Preserve collected run and bundle at {folder}")
            path.write_text(payload)
    maximum = max(t["tokens"] + t["body"]["max_tokens"] for t in tasks.values())
    print(folder, remote.digest(tasks), len(plan), "requests, maximum budget", maximum)
    (out / "data").mkdir(parents=True, exist_ok=True)
    table("configuration", "Selected edge deployment", "Final validation protocol   •   Qwen2.5-3B-Instruct   •   Q4_K_M",
          "Setting|Planned configuration", [1.98, 4.16], [
              ["Runtime", "llama.cpp b11429 on lab-test, CPU only"],
              ["Capacity", "2 threads, 2048 tokens, 1 slot"],
              ["Instructions", "Generic, with supplied machine context"],
              ["Prefix reuse", "Requested per completion, checked via cache_n"],
              ["Generation", "Temperature 0, top-p 1, seed 42"],
              ["Output caps", "64 strict / 256 semantic tokens"],
              ["Schedule", "1 separate warm-up, 24 cases in order, 3 s gaps"],
              ["Access route", "Dashboard client to gateway across agents"],
          ], ["The 24 cases use the frozen relaxed workload. Runtime reuse requires measured evidence."],
          left=(0, 1), root=out)


def unique(pairs):
    if len(dict(pairs)) != len(pairs):
        raise ValueError("Duplicate key in semantic review")
    return dict(pairs)


def grades(review, path):
    decisions = json.loads(path.read_text(), object_pairs_hook=unique)
    ids = {entry["request_id"] for entry in review}
    if len(ids) != 9 or set(decisions) != ids:
        raise ValueError("Expected exactly nine matching semantic request IDs")
    counts = Counter()
    for item in decisions.values():
        if (not isinstance(item, dict) or item.get("grade") not in ("Pass", "Review", "Fail")
                or not isinstance(item.get("reason"), str) or not item["reason"].strip()):
            raise ValueError("Each semantic judgment needs a valid grade and supporting reason")
        counts[item["grade"]] += 1
    return counts


def summary(rows, window):
    if (len(rows) != 25 or rows[0]["experiment"] != remote.FINAL or
            any(r["status"] != "completed" for r in rows) or rows[0]["cached_tokens"] != 0):
        raise ValueError("Need a complete final block with zero reuse on the separate warm-up")
    if window["coverage"] != "complete" or not window.get("scope_verified"):
        raise ValueError("Need complete resource coverage and verified cgroup membership")
    batch = rows[1:]
    reused = sum(r["cached_tokens"] > 0 for r in batch)
    if not reused:
        raise ValueError("No runtime evidence of measured prefix reuse")
    for key in ("process_steady_cpu_pct", "process_cpu_s_per_request", "rss_bytes_peak", "container_bytes_peak"):
        if window.get(key) is None or not math.isfinite(window[key]) or window[key] <= 0:
            raise ValueError("Unavailable resource measurement: " + key)
    def total(key):
        return sum(r[key] for r in batch)

    def mid(key):
        values = [r[key] for r in batch if r.get(key) is not None]
        if not values or not all(math.isfinite(v) and v >= 0 for v in values):
            raise ValueError("Missing or invalid metric: " + key)
        return median(values)

    statuses = Counter(r["status"] for r in rows)
    info = dict(attempts=len(rows), successful=statuses["completed"], failed=statuses["failed"], measured=len(batch),
                strict_hits=sum(r["quality_pass"] is True for r in batch),
                warmup_cached=rows[0]["cached_tokens"], reused=reused, no_reuse=len(batch)-reused,
                input_tokens=total("prompt_tokens"), cached_tokens=total("cached_tokens"),
                prefill_tokens=total("prefill_tokens"), output_tokens=total("completion_tokens"),
                cache_percent=100*total("cached_tokens")/total("prompt_tokens"),
                decode_n=sum(r["completion_tokens"] > 1 for r in batch),
                active_cpu_pct=window["process_steady_cpu_pct"], cpu_s=window["process_cpu_s_per_request"],
                rss_mib=window["rss_bytes_peak"]/2**20, cgroup_mib=window["container_bytes_peak"]/2**20)
    for field in ("client_total_ms", "client_first_text_ms", "ttft_ms", "prefill_tokens_per_second",
                  "decode_tokens_per_second"):
        info[field] = mid(field)
    return info


def analyze(folder, same_clock):
    raw = folder / "raw"
    path = raw / (BLOCK + ".jsonl")
    if set(raw.glob("*.jsonl")) != {path} or set(raw.glob("*.csv")) - {path.with_suffix(".csv")}:
        raise ValueError("Use one final3b block in its own directory")
    rows = transfer.requests(capture(folder, path), folder)
    if rows[0]["experiment"] != remote.FINAL:
        raise ValueError("Expected the final validation protocol")
    if path.with_suffix(".csv").exists():
        capture(folder, path.with_suffix(".csv"))
    datasance.render_remote(folder, same_clock)
    validation = json.loads((folder / "validation.json").read_text())
    if validation["findings"] or validation["failures"]:
        raise ValueError("Review validation.json before publication")
    window, = json.loads((folder / "resource-summary.json").read_text())
    info = summary(rows, window)
    (folder / "final-summary.json").write_text(json.dumps(info, indent=2, allow_nan=False)+"\n")
    review = [{k: e[k] for k in ("request_id", "case", "body", "expected", "answer", "stop_type")}
              for e in json.loads((folder / "review.json").read_text()) if e["grading"] == "semantic"]
    (folder / "semantic-review.json").write_text(json.dumps(review, indent=2, ensure_ascii=False)+"\n")
    print("Validated. Review semantic-review.json privately before publication.")
    return info, review


def publish(info, counts, out=OUT):
    (out / "data").mkdir(parents=True, exist_ok=True)
    (out / "data" / "summary.json").write_text(json.dumps(
        dict(info, semantic={k: counts[k] for k in ("Pass", "Review", "Fail")}),
        indent=2, allow_nan=False)+"\n")
    latency = info["client_total_ms"]/1000
    rate = info["decode_tokens_per_second"]
    cpu = info["cpu_s"]
    reuse = info["cache_percent"]
    table("measurements", "Final 3B validation", "One sequential block   •   24 industrial cases   •   Warm-up excluded",
          "Measurement|Result|Basis", [2.15, 1.49, 2.91], [
              ["Completed", f"{info['successful']} / {info['attempts']}", "Including separate warm-up"],
              ["Client response", f"{latency:.2f} s", "To terminal metrics"],
              ["Client first text", f"{info['client_first_text_ms']/1000:.2f} s", "First nonempty text"],
              ["Backend TTFT", f"{info['ttft_ms']/1000:.2f} s", "From backend submission"],
              ["Prefill", f"{info['prefill_tokens_per_second']:.2f} tok/s", "New input tokens only"],
              ["Decode", f"{rate:.2f} tok/s", f"After token one, n = {info['decode_n']}"],
              ["Input / generated", f"{info['input_tokens']} / {info['output_tokens']}", "Token totals across cases"],
              ["Cached / new", f"{info['cached_tokens']} / {info['prefill_tokens']}", f"{reuse:.1f}% of all input reused"],
              ["Reuse / zero reuse", f"{info['reused']} / {info['no_reuse']}", "Requests by runtime counters"],
              ["Active process CPU", f"{info['active_cpu_pct']:.1f}%", "100% per logical core"],
              ["CPU cost", f"{cpu:.2f} s/req", "Bracketed process mean"],
              ["Peak process RSS", f"{info['rss_mib']:,.1f} MiB", "Resident process pages"],
              ["Peak cgroup", f"{info['cgroup_mib']:,.1f} MiB", "Container memory charges"],
          ], ["Request medians for times and rates. Sampled peaks cover the full window, including warm-up.",
              "This block characterizes one deployment. It does not isolate the effect of caching."],
          left=(0, 2), root=out)
    p = Page("conclusion", "Industrial validation on the edge",
             "Qwen2.5-3B   •   Generic prompt, prefix reuse   •   24 development cases", 6.68, 3.94, True, root=out)
    for i, (key, value) in enumerate([("Client median", f"{latency:.2f} s"), ("Decode median", f"{rate:.2f} tok/s"),
                                       ("CPU per case", f"{cpu:.2f} s"), ("Input reused", f"{reuse:.1f}%")]):
        x = .18 + 1.62*i
        p.text(x, .92, key, 9.7, MUTED)
        p.text(x, 1.22, value, 13.6, MODELS["3B"], True)
    for i, (label, cells) in enumerate([("Strict extraction", [("Hit", info["strict_hits"]), ("Miss", 15-info["strict_hits"])]),
                                        ("Semantic review", [(k, counts[k]) for k in ("Pass", "Review", "Fail")])]):
        n = sum(v for _, v in cells)
        y = 1.76 + .83*i
        p.text(.18, y, label, color=BLUE, bold=True)
        p.text(6.47, y, "   ·   ".join(f"{k} {v}/{n}" for k, v in cells), 10, INK, align="right")
        x = .18
        for key, number in cells:
            for _ in range(number):
                p.box(x, y+.19, 6.31/n-.025, .25, QUALITY[key])
                p.text(x+(6.31/n-.025)/2, y+.315, key[0], 9, bold=True, align="center")
                x += 6.31/n
    p.text(.18, 3.44, "Provisional AI-assisted semantic grades. Reviews remain unresolved.", 9.4, MUTED)
    p.text(.18, 3.68, "One observation per case. No causal estimate of cache speedup.", 9.4, MUTED)
    p.save()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("prepare", "report", "publish"))
    parser.add_argument("--same-clock", action="store_true", help="Operator confirms gateway/runtime UTC alignment")
    args = parser.parse_args()
    if args.action == "prepare":
        prepare()
        return
    info, review = analyze(RUN, args.same_clock)
    if args.action == "publish":
        publish(info, grades(review, RUN / "semantic.json"))


if __name__ == "__main__":
    os.umask(0o077)
    main()
