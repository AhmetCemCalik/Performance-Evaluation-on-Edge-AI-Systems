"""Local analysis of checked remote blocks. Input files live in RUN/raw/."""
import json
import statistics
from collections import Counter, defaultdict

from .benchmark import FIELDS, summarize
from .compare import save_table
from .report import table
from .remote import FINAL, FROZEN_PHASES, GROUNDED, runtime, workload
from .transfer import requests, resources

CLIENT = ("gateway_elapsed_ms", "client_headers_ms", "client_metadata_ms",
          "client_first_text_ms", "client_stream_ms", "client_total_ms")


def window(samples, batch, same_clock):
    """Classify coverage before computing any steady inference costs."""
    from datetime import datetime
    result = dict(coverage="unverified", alignment_guard_s=0.05, required_margin_s=5,
                  sample_target_s=0.5, same_clock_confirmed=same_clock)
    pairs = list(zip(samples, samples[1:]))
    for a, b in pairs:
        b["interval_s"] = b["uptime_s"] - a["uptime_s"]
    result["max_gap_s"] = max((b["interval_s"] for _, b in pairs), default=None)
    if not batch:
        return result
    result.update(run_id=batch[0]["run_id"], location=batch[0]["location"],
                  profile=batch[0]["profile"], experiment=batch[0]["experiment"])
    if "stage" in samples[0] and samples[-1]["stage"] != 3:
        return dict(result, coverage="incomplete_no_end_marker")
    if not all(s.get("unix_ns") for s in samples):
        # Diagnostic only. These bursts cannot be mapped to individual requests.
        active = [s.get("process_cpu_pct") for s in samples[1:]]
        if active and None not in active:
            flags = [v > 10 for v in active]
            bursts = sum(x and not y for x,y in zip(flags,[False]+flags))
            result.update(cpu_bursts_above_10_pct=bursts)
            if bursts < len(batch):
                result["coverage"] = "likely_incomplete_no_utc"
        return result
    if not same_clock:
        return dict(result, coverage="unverified_clock")
    if len(batch) != batch[0]["planned"] or any(r["status"] != "completed" for r in batch):
        return dict(result, coverage="incomplete_requests")
    for s in samples:
        s["utc_s"] = s["unix_ns"] / 1e9
    first = samples[0]
    if any(abs((s["utc_s"] - first["utc_s"]) - (s["uptime_s"] - first["uptime_s"])) > 0.05
           for s in samples):
        return dict(result, coverage="clock_discontinuity")
    if any(b["interval_s"] > 1 or b["utc_s"] <= a["utc_s"] for a,b in pairs):
        return dict(result, coverage="incomplete_sampling_gap")
    spans = []
    for r in batch:
        stamp = datetime.fromisoformat(r["timestamp"])
        if stamp.tzinfo is None:
            return dict(result, coverage="unverified_clock")
        end = stamp.timestamp() + r["gateway_elapsed_ms"]/1000
        start = end - r["total_latency_ms"]/1000
        if spans and start <= spans[-1][1] + 2:
            return dict(result, coverage="ambiguous_request_boundaries")
        spans.append((start, end, r))
    before = datetime.fromisoformat(batch[0]["timestamp"]).timestamp()
    after = spans[-1][1]
    result.update(pre_s=before-first["utc_s"], post_s=samples[-1]["utc_s"]-after)
    if min(result["pre_s"], result["post_s"]) < 5 or next(
            (s["utc_s"] for s in samples if s["stage"] == 2), 0) < after:
        return dict(result, coverage="incomplete_margins")
    if len({(s["pid"],s["start_ticks"],s["scope_verified"]) for s in samples}) != 1:
        return dict(result, coverage="unstable_identity")
    if not first["pid"] or not first["start_ticks"]:
        return dict(result, coverage="unverified_identity")
    result.update(coverage="complete", scope_verified=bool(first["scope_verified"]))
    guard = result["alignment_guard_s"]
    cost_pairs = []
    tokens = 0
    for a,b in pairs:
        x,y = a["utc_s"],b["utc_s"]
        b["interval_kind"] = "other"
        if (before-5 <= x and y <= before-guard) or (after+guard <= x and y <= after+5):
            b["interval_kind"] = "idle"
        for start,end,r in spans:
            if start+guard <= x and y <= end-guard:
                b["interval_kind"] = r["phase"]
                b["case"] = r["case"]
    for start,end,r in spans:
        if r["phase"] == "steady":
            left = max(i for i,s in enumerate(samples) if s["utc_s"] <= start-guard)
            right = min(i for i,s in enumerate(samples) if s["utc_s"] >= end+guard)
            if cost_pairs and left < cost_pairs[-1][1]:
                return dict(result, coverage="overlapping_brackets")
            cost_pairs.append((left,right))
            tokens += r["completion_tokens"]
    result.update(steady_requests=len(cost_pairs), generated_tokens=tokens)
    for kind in ("idle","steady"):
        selected = [b for _,b in pairs if b["interval_kind"] == kind]
        result[kind+"_sampled_s"] = sum(b["interval_s"] for b in selected)
    for label, rate, counter in (("process","process_cpu_pct","process_usec"),
                                 ("cgroup","cpu_pct","usage_usec")):
        if label == "cgroup" and not result["scope_verified"]:
            continue
        if any(s[counter] is None for s in samples):
            continue
        for kind in ("idle","steady"):
            selected = [b for _,b in pairs if b["interval_kind"] == kind]
            if selected:
                result[label+"_"+kind+"_cpu_pct"] = sum(
                    b[rate]*b["interval_s"] for b in selected)/result[kind+"_sampled_s"]
                result[label+"_"+kind+"_peak_pct"] = max(b[rate] for b in selected)
        if cost_pairs and tokens:
            seconds = sum(samples[j][counter]-samples[i][counter] for i,j in cost_pairs)/1e6
            result[label+"_bracket_cpu_s"] = seconds
            result[label+"_cpu_s_per_request"] = seconds/len(cost_pairs)
            result[label+"_cpu_ms_per_generated_token"] = seconds*1000/tokens
    return result


def resource_summary(block, samples, folder, plt):
    series = [("cpu_pct", "Container CPU (%)", 1), ("process_cpu_pct","Process CPU (%)",1),
              ("container_bytes", "Container MiB", 2**20),
              ("rss_bytes", "Process RSS MiB", 2**20)]
    fig, axes = plt.subplots(len(series), 1, figsize=(9, 8), sharex=True, constrained_layout=True)
    summary = dict(block=block, samples=len(samples), duration_s=samples[-1]["elapsed_s"],
                   limit_bytes=samples[-1]["limit_bytes"])
    for ax, (key, label, divisor) in zip(axes, series):
        values = [r[key] for r in samples if r[key] is not None]
        summary[key + "_mean"] = statistics.mean(values) if values else None
        if key.endswith("cpu_pct") and len(values) == len(samples)-1 and values:
            summary[key + "_mean"] = sum(s[key]*s["interval_s"] for s in samples[1:])/summary["duration_s"]
        summary[key + "_peak"] = max(values, default=None)
        ax.set_ylabel(label)
        if values:
            ax.plot([r["elapsed_s"] for r in samples],
                    [None if r[key] is None else r[key]/divisor for r in samples])
        else:
            ax.text(.5, .5, "Unavailable", ha="center")
    for key in ("oom", "oom_kill", "nr_throttled", "throttled_usec"):
        a, b = samples[0][key], samples[-1][key]
        summary[key + "_delta"] = None if None in (a,b) or b < a else b-a
    axes[-1].set_xlabel("Seconds since sampler start")
    fig.suptitle(block)
    fig.savefig(folder / (block + "-resources.png"))
    plt.close(fig)
    return summary


def check_protocol(rows, notes):
    if len({r["delay_s"] for r in rows}) > 1:
        raise ValueError("Different pacing. Analyze in separate folders.")
    deadlines = sorted({r["timeout_s"] for r in rows})
    if len(deadlines) > 1:
        counts = Counter(r["run_id"] for r in rows)
        if any(r["status"] != "completed" or counts[r["run_id"]] != r["planned"]
               for r in rows):
            raise ValueError("Different deadlines with incomplete or unsuccessful runs.")
        if any(not 0 < r["wave_s"] < deadlines[0] for r in rows):
            raise ValueError("Requests outside the shortest deadline. Analyze separately.")
        notes.append(f"Different timeout ceilings: {deadlines} seconds. All requests completed.")


def render_remote(folder, same_clock=False):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    raw = folder / "raw"
    rows, notes, resource_rows, resource_stats = [], [], [], []
    groups = defaultdict(list)
    seen, blocks = set(), {}
    for path in sorted(raw.glob("*.jsonl")):
        batch = requests(path.read_bytes(), folder)
        first = batch[0]
        if first["run_id"] in seen:
            raise ValueError("Duplicate block")
        seen.add(first["run_id"])
        blocks[path.stem] = batch
        if len(batch) != first["planned"]:
            notes.append(f"{path.stem} incomplete ({len(batch)}/{first['planned']})")
        for row in batch:
            row["block"] = path.stem
            rows.append(row)
            if row["phase"] == "steady":
                groups[tuple(row[k] for k in ("case","location","profile"))].append(row)
    if not rows:
        raise ValueError("Place validated JSONL blocks under RUN/raw/")
    if len({r["workload_sha256"] for r in rows}) != 1:
        raise ValueError("Analyze different workloads in separate folders")
    if any(r["experiment"] == FINAL for r in rows) and len(blocks) != 1:
        raise ValueError("Final validation requires a dedicated single block")
    if any(r["experiment"] == GROUNDED for r in rows):
        if any(r["experiment"] != GROUNDED for r in rows) or len({b[0]["profile"] for b in blocks.values()}) != len(blocks):
            raise ValueError("Use a separate grounded folder with one block per profile")
    builds = {r["runtime_build"] for r in rows if r["status"] == "completed"}
    if len(builds) > 1:
        raise ValueError("Different runtime builds. Analyze in separate folders.")
    check_protocol(rows, notes)
    for path in sorted(raw.glob("*.csv")):
        if path.stem not in blocks:
            notes.append(f"Unpaired sampler {path.stem}")
        samples = resources(path.read_bytes())
        info = window(samples, blocks.get(path.stem), same_clock)
        if info["coverage"] != "complete":
            notes.append(f"{path.stem} resources: {info['coverage']}")
        elif not info["scope_verified"]:
            notes.append(f"{path.stem} cgroup membership unverified")
        resource_rows.extend(dict(block=path.stem, **s) for s in samples)
        resource_stats.append(dict(resource_summary(path.stem, samples, folder, plt), **info))
    for name in sorted(set(blocks) - {p.stem for p in raw.glob("*.csv")}):
        notes.append(f"{name} resources: missing")
    if resource_rows:
        save_table(folder, "resources", resource_rows)
        save_table(folder, "resource-summary", resource_stats)
    comparison = []
    for (case, location, profile), batch in sorted(groups.items()):
        active = sum(r["wave_s"] for r in batch)
        stats = summarize(batch, active, FIELDS + CLIENT)
        good = [r for r in batch if r["status"] == "completed"]
        checks = [r["quality_pass"] for r in good if r.get("quality_pass") is not None]
        # Only include elapsed gaps within a single case in a single execution block.
        paced = active + sum(r["delay_s"] for r, prior in zip(batch[1:],batch)
                             if r["block"] == prior["block"])
        stats.update(case=case, location=location, profile=profile, quality_n=len(checks),
                     quality_match=statistics.mean(checks) if checks else None,
                     timeouts=sum(r["error"] == "timeout" for r in batch),
                     paced_requests_per_s=len(good)/paced,
                     paced_tokens_per_s=sum(r["completion_tokens"] for r in good)/paced)
        comparison.append(stats)
    save_table(folder, "requests", [{k:v for k,v in r.items() if k != "answer"} for r in rows])
    save_table(folder, "comparison", comparison)
    errors = Counter(r["error"] for r in rows if r["error"])
    validation = dict(attempts=len(rows), findings=notes, failures=errors,
                      runtime_builds=sorted(builds), workload_sha256=rows[0]["workload_sha256"])
    if rows[0]["experiment"] == FINAL:
        measured = [r for r in rows if r["phase"] == "steady" and r["status"] == "completed"]
        hits = sum(r["cached_tokens"] > 0 for r in measured)
        validation.update(completed=sum(r["status"] == "completed" for r in rows),
                          warmup_cached_tokens=rows[0].get("cached_tokens"), reused_requests=hits,
                          zero_reuse_requests=len(measured)-hits)
        if rows[0].get("cached_tokens") != 0:
            notes.append("Warm-up did not demonstrate zero initial reuse")
        if not hits:
            notes.append("No measured prefix reuse verified")
    if rows[0]["experiment"] in (GROUNDED, FINAL):
        for key in ("prompt_profile", "system_prompt_sha256"):
            validation[key] = next((r[key] for r in rows if r["status"] == "completed"), None)
    (folder / "validation.json").write_text(json.dumps(validation, indent=2))
    phase = rows[0]["experiment"]
    cfg = runtime(phase)
    lines = ["# Datasance inference evaluation", "",
             f"Runtime {', '.join(sorted(builds)) or 'unverified'} · CPU threads {cfg['threads']} · "
             f"{cfg['context']} context · 1 slot · cache {'requested' if cfg['cache_prompt'] else 'off'}",
             "",
             f"{len(rows)} attempts including warm-ups. {sum(errors.values())} unsuccessful.",
             *[f"- {k} × {v}" for k,v in errors.items()], *notes, "",
             "Steady requests only. Medians in ms unless indicated. P95 is exploratory below 20 samples.",
             "Client time ends at terminal metrics. Gateway time includes preparation. Backend time "
             "starts at completion submission. Differences include processing and transport.", "",
             *table(["Case","Location","Profile","OK / attempts","Client first text","Client total",
                     "Client p95","Gateway","Backend","TTFT","Decode tok/s","Strict match (fraction)"],
                    [[s["case"],s["location"],s["profile"],f"{s['completed']}/{s['requests']}",
                      s["client_first_text_ms_median"],s["client_total_ms_median"],s["client_total_ms_p95"],
                      s["gateway_elapsed_ms_median"],s["total_latency_ms_median"],s["ttft_ms_median"],
                      s["decode_tokens_per_second_median"],s["quality_match"]] for s in comparison]),
             "", "Strict match checks single-value industrial answers only. Null indicates unavailable. "
             "Active throughput excludes delays. Paced throughput includes configured gaps within each case."]
    if phase == FINAL:
        cached = sum(r["cached_tokens"] for r in measured)
        new = sum(r["prefill_tokens"] for r in measured)
        lines += ["", "## Slot prefix reuse", "",
                  f"Warm-up cached tokens: {validation['warmup_cached_tokens']}. "
                  f"Completed measured requests: {len(measured)}, with reuse: {hits}, zero reuse: {len(measured)-hits}.",
                  f"Runtime input totals: {cached} cached, {new} newly processed. "
                  "Zero reuse alone cannot establish that the slot was empty. No causal speedup estimate."]
    if resource_stats:
        lines += ["", "## Resource windows", "", "Whole sampler windows include idle time. Peaks are sampled.",
                  *table(["Block","Window mean cgroup CPU %","Peak container MiB","Peak process RSS MiB","OOM kills"],
                         [[s["block"],s["cpu_pct_mean"],
                           *[s[k]/2**20 if s[k] is not None else None for k in
                             ("container_bytes_peak","rss_bytes_peak")],s["oom_kill_delta"]]
                          for s in resource_stats])]
        lines += ["", "Process CPU uses duration-weighted intervals inside the steady backend window. "
                  "Idle uses the outer five-second margins. Cost estimates sum CPU deltas bracketing "
                  "steady requests, including prefill and any boundary activity. No idle subtraction.",
                  *table(["Block","Coverage","Idle %","Active %","Active peak %","CPU s/request","CPU ms/output token"],
                         [[s["block"],s["coverage"],s.get("process_idle_cpu_pct"),
                           s.get("process_steady_cpu_pct"),s.get("process_steady_peak_pct"),
                           s.get("process_cpu_s_per_request"),s.get("process_cpu_ms_per_generated_token")]
                          for s in resource_stats])]
    if phase in FROZEN_PHASES:
        tasks = workload(phase, folder)
        review = []
        for r in rows:
            if r["phase"] != "steady":
                continue
            t = tasks[r["case"]]
            entry = {k: r.get(k) for k in ("block", "profile", "case", "request_id", "status",
                                           "stop_type", "answer", "quality_pass", "prompt_profile", "system_prompt_sha256")}
            review.append(dict(entry, source=t["source"], body=t["body"],
                               grading=t["check"] or "semantic", expected=t["expected"]))
        (folder / "review.json").write_text(json.dumps(review, indent=2, ensure_ascii=False)+"\n")
        lines += ["", "## Industrial review", "",
                  "Use review.json for steady answers. Score semantic answers separately. "
                  "Require every rubric criterion and no unsupported claims. Check length stops. "
                  "Report failed requests separately from completed answers.", ""]
        for block in blocks:
            done = [e for e in review if e["block"] == block and e["status"] == "completed"]
            auto = [e["quality_pass"] for e in done if e["grading"] != "semantic"]
            lines.append(f"- {block} — {len(done)}/24 completed, {sum(auto)}/{len(auto)} "
                         f"automatic matches, {len(done)-len(auto)} for semantic review.")
    (folder / "report.md").write_text("\n".join(lines)+"\n")
    if comparison:
        fig, axes = plt.subplots(1, 3, figsize=(13, max(3, len(comparison)*.35+1)),
                                 sharey=True, constrained_layout=True)
        labels = [" ".join(s[k] for k in ("case","location","profile")) for s in comparison]
        for ax, (field, title) in zip(axes, [("ttft_ms","Backend TTFT (ms)"),
                                            ("client_total_ms","Client total (ms)"),
                                            ("decode_tokens_per_second","Decode (tok/s)")]):
            ax.barh(labels, [s[field+"_median"] if s[field+"_median"] is not None else float("nan")
                             for s in comparison], color=[{"0.5b":"#127f84","3b":"#d78531","7b":"#6551a2"}[s["profile"]]
                                                         for s in comparison])
            ax.set_title(title)
        fig.suptitle("Steady medians")
        fig.savefig(folder / "performance.png", dpi=140)
        plt.close(fig)
    print(folder / "report.md", validation)
