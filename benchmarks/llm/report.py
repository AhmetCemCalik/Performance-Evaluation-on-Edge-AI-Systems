"""Rebuild paired result tables, figures and Markdown from preserved measurements."""
import argparse
import csv
import json
import statistics
from collections import defaultdict
from pathlib import Path

from .benchmark import summarize
from .compare import plan, save_table

MIB = 2**20
COLORS = {"0.5b": "#006c73", "3b": "#b44a24"}
PLOTS = [
    ("ttft", "First token by prompt length", "Prompt tokens", "Median TTFT (ms)",
     "ttft_ms_median", ["baseline", "prompt-512", "prompt-1024", "prompt-2048"], [128, 512, 1024, 2048]),
    ("decode", "Decode throughput by CPU threads", "CPU threads", "Median tokens/s",
     "decode_tokens_per_second_median", ["threads-1", "threads-2", "baseline", "threads-8"], [1, 2, 4, 8]),
    ("latency", "Total latency by output limit", "Maximum output tokens", "Median latency (ms)",
     "total_latency_ms_median", ["baseline", "output-128", "output-256"], [32, 128, 256]),
    ("memory", "Inference memory by context size", "Context tokens", "Peak sampled RSS (MiB)",
     "peak_rss_mib", ["context-2048", "baseline", "context-8192"], [2048, 4096, 8192]),
]


def validate(folder, info, rows):
    """Check the raw exports, pairing and real cache behavior without dropping bad rows."""
    problems = []
    with (folder / "requests.csv").open(newline="") as csv_file:
        csv_ids = [r.get("request_id") for r in csv.DictReader(csv_file)]
    ids = [r.get("request_id") for r in rows]
    if ids != csv_ids or len(set(ids)) != len(ids) or None in ids:
        problems.append("Missing, duplicated or inconsistent request IDs")
    events = {}
    if (folder / "events.jsonl").exists():
        for line in (folder / "events.jsonl").read_text().splitlines():
            event = json.loads(line)
            events[event["request_id"]] = event
    if len(events) != len(rows) or any(
            not events.get(r.get("request_id"), {}).items() <= r.items() for r in rows
    ) or set(ids) != set(events):
        problems.append("Request and gateway event mismatch")
    expected = set()
    opt = info["settings"]
    for run in plan(opt["primary"], opt["secondary"], info["host"]["logical_cpus"]):
        for phase, n in (("first", 1), ("warmup", opt["warmups"]), ("steady", run.repeats)):
            for wave in range(n):
                for lane in range(run.case.concurrency):
                    expected.add((run.case.experiment, run.launch, phase, wave, lane))
    for profile, pin in info["profiles"].items():
        profile_rows = [r for r in rows if r["profile"] == profile]
        actual = {(r["experiment"], r["launch"], r["phase"], r["wave"], r["lane"])
                  for r in profile_rows}
        if actual != expected or len(profile_rows) != len(expected):
            problems.append(f"{profile} schedule mismatch")
        if any(r["sha256"] != pin["sha256"] or r["revision"] != pin["revision"]
               or r["model"] != pin["model"] for r in profile_rows):
            problems.append(f"{profile} model mismatch")
    prompts = defaultdict(set)
    for r in rows:
        prefix = r["experiment"].startswith("prefix-")
        prompts[(r["target"], r["max_tokens"], prefix, r["phase"], r["wave"])].add(r["prompt_sha256"])
        if r["status"] != "completed":
            continue
        if r["prompt_tokens"] != r["target"] or r["tokenized_prompt_tokens"] != r["target"]:
            problems.append("Unexpected prompt token count")
        if r["cache_prompt"] and r["phase"] != "first":
            if not r["cached_tokens"]:
                problems.append("Prefix reuse was not confirmed by the runtime")
        elif r["cached_tokens"] != 0:
            problems.append("Unexpected or unreported cache use")
        if any(r.get(k) is None for k in ("ttft_ms", "total_latency_ms", "prefill_ms",
               "decode_ms", "decode_tokens_per_second", "prefill_tokens_per_second",
               "inference_cpu_pct", "wave_rss_mean_bytes", "model_load_ms", "completion_tokens")):
            problems.append("Missing required measurements")
    if any(len(values) != 1 for values in prompts.values()):
        problems.append("Input hash mismatch across paired prompts")
    return sorted(set(problems))


def stats(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["experiment"], r["phase"], r["profile"]].append(r)
    result = []
    for (case, phase, name), group in groups.items():
        waves = {(r["launch"], r["wave"]): r for r in group}
        seconds = sum(r["wave_s"] for r in waves.values())
        s = summarize(group, seconds)
        s.update({k: group[0].get(k) for k in (
            "model", "sha256", "revision", "quantization", "runtime", "runtime_build", "hardware",
            "threads", "context", "slots", "concurrency", "target", "max_tokens", "cache_prompt",
            "seed", "temperature", "top_p")})
        timeouts = sum(r.get("error") == "timeout" for r in group)
        s.update(profile=name, experiment=case, phase=phase, waves=len(waves),
                 timeouts=timeouts, timeout_rate=timeouts / len(group))
        samples = sum(w["wave_rss_samples"] for w in waves.values())
        s["avg_rss_mib"] = (sum(w["wave_rss_mean_bytes"] * w["wave_rss_samples"]
                                  for w in waves.values() if w["wave_rss_samples"]) / samples / MIB
                            if samples else None)
        peaks = [w["wave_rss_peak_bytes"] for w in waves.values() if w["wave_rss_samples"]]
        s["peak_rss_mib"] = max(peaks) / MIB if peaks else None
        launches = {r["launch"]: r for r in group}
        for field in ("model_load_ms", "startup_ms", "cached_tokens", "prefill_tokens"):
            source = launches.values() if field.endswith("_ms") else group
            values = [r[field] for r in source if r.get(field) is not None]
            s[field + "_median"] = statistics.median(values) if values else None
        result.append(s)
    return result


def fmt(v, digits=2):
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:,.{digits}f}"
    return str(v)


def plot(folder, by_case):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from matplotlib.ticker import StrMethodFormatter

    def panel(ax, spec):
        _, title, xlabel, ylabel, metric, cases, ticks = spec
        for j, (profile, color) in enumerate(COLORS.items()):
            points = [by_case.get((case, profile), {}).get(metric) for case in cases]
            present = [(i, x) for i, x in enumerate(points) if x is not None]
            bars = ax.bar([i + (j - 0.5) * 0.37 for i, _ in present],
                          [x for _, x in present], 0.35, color=color, label=profile.upper())
            for b, (_, value) in zip(bars, present):
                ax.annotate(fmt(value, 0 if value >= 100 else 1),
                            (b.get_x() + b.get_width()/2, value),
                            ha="center", xytext=(0, 5), textcoords="offset points",
                            fontsize=9, color=color, fontweight="bold")
        ax.set_xticks(range(len(ticks)), [f"{x:,}" for x in ticks])
        ax.set_xlabel(xlabel, labelpad=9)
        ax.set_ylabel(ylabel, labelpad=9)
        ax.yaxis.set_major_formatter(StrMethodFormatter("{x:,.0f}"))
        ax.set_title(title, loc="left", fontsize=15, weight="bold", pad=16)
        ax.set_axisbelow(True)
        ax.grid(axis="y", color="#dce4e7", linewidth=0.8)
        ax.spines[:].set_visible(False)
        ax.tick_params(length=0, pad=7)
        ax.margins(y=0.23)

    with plt.rc_context({"font.family": "DejaVu Sans", "text.color": "#152c3e",
                         "axes.labelcolor": "#344e62", "xtick.color": "#344e62",
                         "ytick.color": "#344e62"}):
        fig, axes = plt.subplots(2, 2, figsize=(15, 10))
        fig.subplots_adjust(top=.84, bottom=.105, left=.075, right=.98, wspace=.25, hspace=.49)
        for ax, spec in zip(axes.flat, PLOTS):
            panel(ax, spec)
            single, chart = plt.subplots(figsize=(8.7, 5.2))
            panel(chart, spec)
            chart.legend(loc="upper right", frameon=False, ncol=2)
            single.tight_layout(pad=1.6)
            single.savefig(folder / (spec[0] + ".png"), dpi=165)
            plt.close(single)
        fig.text(.04, .943, "Qwen2.5 Instruct   /   CPU inference", fontsize=23, weight="bold")
        fig.text(.04, .906, "Q4_K_M    •    llama.cpp b11429    •    Steady requests only",
                 color="#466277", fontsize=12)
        fig.legend(*axes.flat[0].get_legend_handles_labels(), loc="upper right",
                   bbox_to_anchor=(.97, .97), frameon=False, ncol=2, fontsize=14)
        fig.text(.04, .018, "Baseline: 128 prompt tokens, up to 32 generated tokens, 4 threads, "
                 "4,096 context, 1 slot. Each panel varies one setting.", color="#466277")
        fig.savefig(folder / "overview.png", dpi=155)
        plt.close(fig)


def table(headers, rows):
    def line(items):
        return "| " + " | ".join(fmt(v) for v in items) + " |"
    return [line(headers), line(["---"] + ["---:"] * (len(headers)-1)),
            *(line(row) for row in rows), ""]


def findings(idx, profile):
    """Compare matched cases, excluding partial or unavailable observations."""
    def value(case, field):
        row = idx.get((case, profile), {})
        if row.get("requests") == row.get("completed"):
            return row.get(field)

    lines = []
    pairs = [
        ("prompt-2048", "baseline", "ttft_ms_median",
         "Expanding the prompt from 128 to 2,048 tokens changed median TTFT"),
        ("threads-8", "threads-1", "decode_tokens_per_second_median",
         "Moving from one CPU thread to eight changed median decode throughput"),
        ("concurrent-4", "concurrent-1", "aggregate_tokens_per_second",
         "Moving from one to four simultaneous requests changed aggregate throughput"),
        ("concurrent-4", "concurrent-1", "total_latency_ms_median",
         "Over that concurrency range, median request latency changed"),
    ]
    for end, start, key, label in pairs:
        a, b = value(start, key), value(end, key)
        if a and b:
            units = "ms" if "_ms_" in key else "tokens/s"
            lines.append(f"- {label} from {a:,.2f} to {b:,.2f} {units} ({b/a:.2f}×).")
    fresh = value("prefix-fresh", "ttft_ms_median")
    reuse = value("prefix-reuse", "ttft_ms_median")
    cached = value("prefix-reuse", "cached_tokens_median")
    if fresh and reuse and cached:
        lines.append(f"- With a median {cached:g} of 512 input tokens cached, median TTFT "
                     f"changed from {fresh:,.2f} to {reuse:,.2f} ms ({100*(reuse/fresh-1):+.1f}%).")
    for limit in (128, 256):
        actual = value(f"output-{limit}", "completion_tokens_median")
        if actual is not None and actual < limit:
            lines.append(f"- At the {limit}-token limit the median completion was {actual:g} tokens. "
                         "Compare decode rates alongside total latency when output lengths differ.")
    return lines


def markdown(info, raw, summaries):
    host = info["host"]
    steady = [s for s in summaries if s["phase"] == "steady"]
    idx = {(s["experiment"], s["profile"]): s for s in steady}
    cases = list(dict.fromkeys(s["experiment"] for s in steady))
    ordered = [idx[c, p] for c in cases for p in COLORS if (c, p) in idx]
    baseline = [idx.get(("baseline", p), {}) for p in COLORS]
    lines = ["# Qwen2.5 Instruct CPU performance comparison", "",
             f"{host['cpu']} · {host['os']} · {host['logical_cpus']} logical CPUs · "
             f"{host['memory_bytes']/2**30:.1f} GiB RAM · Python {host['python']}", "",
             f"Started {info['started']} · {info['completed_launches']} of "
             f"{info['planned_launches']} planned launches completed. "
             f"{len(raw)} requests across all phases, "
             f"{sum(r['status'] != 'completed' for r in raw)} unsuccessful, "
             f"{sum(r.get('error') == 'timeout' for r in raw)} timed out.", ""]
    if info["failures"] or info["skipped"] or info["completed_launches"] != info["planned_launches"]:
        lines += ["**Incomplete run.** See run.json for failed, pending or skipped cases.",
                  str(info["failures"] + info["skipped"]), ""]
    if info.get("validation"):
        lines += ["**Validation findings**", "", *("- " + p for p in info["validation"]), ""]
    if any(r["model_load_ms"] is None or not r["wave_rss_samples"] for r in raw):
        lines += ["Some load timings or RSS samples were unavailable. See requests.csv.", ""]
    lines += ["## Primary comparison", "",
              "128 prompt tokens, up to 32 completion tokens, four CPU threads, "
              "4,096 context tokens, one slot, no prompt reuse. All latency values are in ms.", ""]
    metrics = [("Steady requests", "requests"), ("Actual prompt tokens", "prompt_tokens_median"),
               ("Actual output tokens", "completion_tokens_median"), ("Model load", "model_load_ms_median"),
               ("Process to readiness", "startup_ms_median"), ("TTFT", "ttft_ms_median"),
               ("TTFT p95", "ttft_ms_p95"), ("TTFT sample SD", "ttft_ms_sd"),
               ("Prefill", "prefill_ms_median"), ("Prefill tokens/s", "prefill_tokens_per_second_median"),
               ("Decode", "decode_ms_median"), ("Decode tokens/s", "decode_tokens_per_second_median"),
               ("Observed stream tokens/s", "observed_tokens_per_second_median"),
               ("Total latency", "total_latency_ms_median"), ("Total p95", "total_latency_ms_p95"),
               ("Total sample SD", "total_latency_ms_sd"), ("Process CPU %", "inference_cpu_pct_median"),
               ("Host CPU %", "gateway_host_cpu_pct_median"), ("Average RSS MiB", "avg_rss_mib"),
               ("Peak sampled RSS MiB", "peak_rss_mib"), ("Errors including timeouts", "failed"),
               ("Timeouts", "timeouts")]
    lines += table(["Metric (median unless labeled)", "0.5B", "3B"],
                   [[label, *(s.get(key) for s in baseline)] for label, key in metrics])
    lines += ["## Trade-offs", ""]
    for key, label in [("ttft_ms_median", "median time to first token"),
                       ("total_latency_ms_median", "median total latency"),
                       ("decode_tokens_per_second_median", "median decode throughput"),
                       ("avg_rss_mib", "average inference RSS")]:
        a, b = [s.get(key) for s in baseline]
        if a and b:
            lines.append(f"- 3B {label} was {b/a:.2f}× the 0.5B value.")
    for name in COLORS:
        results = findings(idx, name)
        if results:
            lines += ["", f"### {name.upper()} sensitivity to configuration", "", *results]
    lines += ["", "This measures speed and memory only. It provides no evidence of a difference "
              "in answer quality. Treat results as host-specific. The 3B Qwen Research License "
              "limits use to non-commercial evaluation or research unless separately licensed.",
              "", "![Performance overview](overview.png)", "",
              "## First request after startup versus steady state", "",
              "Each launch begins with an empty inference slot. Model loading is measured separately. "
              "The first and steady columns refer to the same generation settings.", ""]
    lines += table(["Model", "Phase", "N", "TTFT", "Total", "Total p95", "Decode tok/s"],
                   [[s["profile"], s["phase"], s["requests"], s["ttft_ms_median"],
                     s["total_latency_ms_median"], s["total_latency_ms_p95"],
                     s["decode_tokens_per_second_median"]] for s in summaries
                    if s["experiment"] == "baseline"])
    lines += ["## Controlled sweeps", "",
              "Each named setting changes only that variable relative to baseline, except the "
              "concurrency and cache blocks described below. P95 uses nearest rank. SD uses "
              "the sample standard deviation. Short sweeps are exploratory.", ""]
    def block(title, labels, fields):
        lines.extend(["### " + title, ""])
        lines.extend(table(["Case", "Model", *labels],
                           [[s["experiment"], s["profile"], *(s[f] for f in fields)] for s in ordered]))
    block("Backend-facing gateway latency in ms",
          ["OK", "TTFT", "p95", "SD", "Total", "p95", "SD"],
          ["completed", "ttft_ms_median", "ttft_ms_p95", "ttft_ms_sd",
           "total_latency_ms_median", "total_latency_ms_p95", "total_latency_ms_sd"])
    block("Native medians and client throughput",
          ["Prompt", "Cached", "Output", "Prefill ms", "Prefill tok/s", "Decode ms",
           "Decode tok/s", "Aggregate tok/s"],
          ["prompt_tokens_median", "cached_tokens_median", "completion_tokens_median",
           "prefill_ms_median", "prefill_tokens_per_second_median", "decode_ms_median",
           "decode_tokens_per_second_median", "aggregate_tokens_per_second"])
    block("Resources and reliability",
          ["CPU %", "Host %", "Avg MiB", "Peak MiB", "Load ms", "Failed", "Timeouts", "N",
           "Error rate", "Timeout rate"],
          ["inference_cpu_pct_median", "gateway_host_cpu_pct_median", "avg_rss_mib", "peak_rss_mib",
           "model_load_ms_median", "failed", "timeouts", "requests", "error_rate", "timeout_rate"])
    settings = info["settings"]
    lines += ["## Method and interpretation", "",
              f"- {settings['primary']} primary steady waves across three launches per model. "
              f"Each secondary case uses {settings['secondary']} steady waves. Each launch "
              f"starts with a separate first wave and {settings['warmups']} warm-up wave(s).",
              "- Matched cases alternate model order. Only one model is loaded at a time. "
              "Each uses the same rendered token budget, sampling seed 42, temperature 0, "
              "top-p 1, CPU only, batch 512 and microbatch 256. Check prompt_sha256 for "
              "identical normalized input and generation settings.",
              "- Process-cold first requests follow llama.cpp initialization and its internal warm-up. "
              "Filesystem caches are uncontrolled. Model load uses native log timestamps between "
              "loading model and model loaded, including initialization. Startup also includes "
              "file verification, launching the server and polling for readiness.",
              "- TTFT runs from gateway backend submission to first received token. Total ends at "
              "the terminal frame. Neither includes client rendering. Native prefill and decode use "
              "llama.cpp timings. The gateway also records first-to-last token observations.",
              "- The concurrency block fixes four slots and 8,192 total context (2,048 per slot). "
              "Aggregate throughput is completed output tokens divided by summed wave wall time "
              "including client and gateway overhead. CPU is process-wide, 100% per logical CPU. "
              "Concurrent requests overlap and must not be summed.",
              "- Average and peak RSS use one inference PID sampler per HTTP wave (25 ms target "
              "interval). Mean is weighted by sample count. Peaks between samples can be missed. "
              "The statistics cover inference, excluding model loading and the gateway.",
              "- The fresh and reuse cases use matching 512-token prompts, changing a trailing "
              "identifier each wave. Fresh forces full evaluation. Reuse permits slot KV reuse. "
              "Read the native cached counts before interpreting improvements.",
              "- Timing percentiles and SD use available successful observations. Error rate "
              "includes cancellations and timeouts. Null indicates unavailable data. Each phase "
              "has a separate row in comparison.csv. No long-run thermal controls were applied.",
              "", "## Reproduction", "", "Run from the repository root with the verified files "
              f"and llama.cpp {info['runtime']}.", "", "~~~sh", info["command"], "~~~", ""]
    for name, p in info["profiles"].items():
        lines += [f"- [{p['model']}](https://huggingface.co/{p['model']}/tree/{p['revision']}) "
                  f"({p['license']}) · revision `{p['revision']}` · SHA-256 `{p['sha256']}`"]
    return "\n".join(lines) + "\n"


def render(folder):
    info = json.loads((folder / "run.json").read_text())
    rows = json.loads((folder / "requests.json").read_text())
    info["validation"] = validate(folder, info, rows)
    (folder / "validation.json").write_text(json.dumps(dict(
        requests=len(rows), findings=info["validation"]), indent=2))
    summaries = stats(rows)
    save_table(folder, "comparison", summaries)
    (folder / "report.md").write_text(markdown(info, rows, summaries))
    plot(folder, {(s["experiment"], s["profile"]): s for s in summaries if s["phase"] == "steady"})
    print(folder / "report.md")
    if info["validation"]:
        raise SystemExit("Review validation.json for incomplete checks")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("--remote", action="store_true")
    parser.add_argument("--same-clock", action="store_true",
                        help="Operator confirms gateway and sampler share a host UTC clock")
    args = parser.parse_args()
    if args.remote:
        from .datasance import render_remote
        render_remote(args.folder, same_clock=args.same_clock)
    else:
        render(args.folder)
