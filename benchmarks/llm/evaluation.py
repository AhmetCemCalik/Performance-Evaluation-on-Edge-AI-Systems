"""Offline, fixed-cohort analysis for docs/evaluation/experiment-log.md."""
import hashlib
import json
import math
from collections import Counter
from pathlib import Path
from statistics import median, quantiles, stdev

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D

from . import report, transfer
from .compare import RESULTS, plan
from .datasance import check_protocol, window
from .remote import PROFILES

LOCAL = RESULTS / "20261217T114452Z-paired-5593c1d3"
GENERIC = RESULTS / "datasance-v2"
INDUSTRIAL = RESULTS / "datasance-industrial-v2"
OUT = Path("docs/evaluation/figures")
MODELS = ("0.5b", "3b")
COLORS = ("#007578", "#B54618")
INK = "#142C42"
# Judgments refer exclusively to the specific archived responses. See RQ5.
REVIEWED = {
    "industrial05": "7f0a5cbabbf0ad865c5b4978bdd76e723ef17a6781ea2c04577a6b2d08207a8d",
    "industrial3b": "b0ae7d8321d3dd11eaab5d0842c3a5cd715faace2e05e177e1e9af60a79be778",
}
SEMANTIC = {
    "0.5b": ("Fail", "Fail", "Fail", "Review", "Fail", "Fail", "Fail", "Fail", "Fail"),
    "3b": ("Review", "Fail", "Pass", "Fail", "Review", "Fail", "Fail", "Fail", "Fail"),
}


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text())


def local_data():
    rows = [json.loads(line) for line in (LOCAL/"waves.jsonl").read_text().splitlines()]
    run = read(LOCAL/"run.json")
    problems = report.validate(LOCAL, run, rows)
    require(not problems and rows == read(LOCAL/"requests.json"), f"Local mismatch {problems}")
    cases = {p.case.experiment: p for p in plan()}
    for r in rows:
        p = cases[r["experiment"]]
        c = p.case
        expected = dict(PROFILES[r["profile"]], threads=c.threads, threads_batch=c.threads,
                        context=c.context, slots=c.slots, cache_prompt=p.reuse, target=c.target,
                        max_tokens=c.limit, concurrency=c.concurrency, gpu_layers=0,
                        runtime_build="b11429-d81235049", status="completed")
        require(expected.items() <= r.items() and 0 < r["completion_tokens"] <= c.limit,
                f"Local configuration mismatch {c.experiment}")
    print("Local", Counter(r["phase"] for r in rows), Counter(r["stop_type"] for r in rows))
    return {(x["profile"], x["experiment"]): x for x in report.stats(rows) if x["phase"] == "steady"}


def distribution(values):
    q1, mid, q3 = quantiles(values, method="inclusive")
    return dict(n=len(values), median=mid, q1=q1, q3=q3, sd=stdev(values),
                p95=sorted(values)[math.ceil(len(values)*.95)-1])


def remote_data(folder):
    blocks, samples, summary = {}, {}, {}
    all_rows = []
    for path in sorted((folder/"raw").glob("*.jsonl")):
        key = path.stem
        raw = transfer.verified_raw(path)
        csv = transfer.verified_raw(path.with_suffix(".csv"))
        if folder == INDUSTRIAL:
            require(hashlib.sha256(raw).hexdigest() == REVIEWED[key], "Reassess changed answers")
        rows = transfer.requests(raw, folder)
        s = transfer.resources(csv)
        w = window(s, rows, same_clock=True)  # Original study assumption, see log
        require(w["coverage"] == "complete" and w["scope_verified"], f"{key} coverage")
        for r in rows:
            require(r["cached_tokens"] == 0 and r["delay_s"] == 3 and
                    r["observed_stream_tokens"] == r["completion_tokens"] and
                    r["hardware"] == "lab-test" and r["runtime_build"] == "b11429-d81235049",
                    f"{key} protocol mismatch")
        a = [r for r in rows if r["phase"] == "steady"]
        stats = {f: distribution([r[f] for r in a]) for f in
                 ("client_total_ms", "ttft_ms", "prefill_tokens_per_second", "decode_tokens_per_second")}
        for f, g in (("client_total_ms", "gateway_elapsed_ms"), ("gateway_elapsed_ms", "total_latency_ms"),
                     ("client_total_ms", "total_latency_ms")):
            stats[f+" minus "+g] = distribution([r[f]-r[g] for r in a])
        stats.update(peak_rss_mib=max(x["rss_bytes"] for x in s)/2**20,
                     peak_cgroup_mib=max(x["container_bytes"] for x in s)/2**20,
                     samples=len(s), attempts=len(rows), steady_stops=Counter(r["stop_type"] for r in a),
                     deadline_s=rows[0]["timeout_s"], max_wave_s=max(r["wave_s"] for r in rows),
                     strict_matches=sum(r.get("quality_pass") is True for r in a),
                     **w)
        blocks[key], samples[key], summary[key] = a, s, stats
        all_rows.extend(rows)
    notes = []
    check_protocol(all_rows, notes)
    require(len(all_rows) == (50 if folder == INDUSTRIAL else 156), "Unexpected cohort")
    require(len({r["workload_sha256"] for r in all_rows}) == 1, "Workload changed")
    require(len({r["request_id"] for r in all_rows}) == len(all_rows), "Repeated ID")
    def schedule(profile):
        return [(r["location"], r["phase"], r["case"], r["request_sha256"])
                for r in all_rows if r["profile"] == profile]
    require(schedule("0.5b") == schedule("3b"), "Different schedules or request bodies")
    print(folder.name, len(all_rows), "attempts", len(blocks), "windows", notes)
    return blocks, samples, summary


def canvas(title, subtitle, count, height=4.1, rows=1):
    fig, axes = plt.subplots(rows, count, figsize=(11, height), squeeze=False)
    fig.subplots_adjust(left=.07, right=.98, bottom=.68/height, top=1-1.17/height,
                        wspace=.42, hspace=.65)
    fig.text(.03, 1-.33/height, title, fontsize=17, weight="bold")
    fig.text(.03, 1-.61/height, subtitle, fontsize=10.5, color="#476074")
    for ax in axes.flat:
        ax.grid(axis="y", color="#DFE6ED", linewidth=.7)
        ax.set_axisbelow(True)
        ax.tick_params(length=0, pad=6)
    return fig, axes.flatten()


def save(fig, name):
    for ext in ("pdf", "png"):
        fig.savefig(OUT/f"{name}.{ext}", dpi=300, metadata={"CreationDate": None} if ext == "pdf" else {})
    plt.close(fig)


def bars(title, subtitle, metrics, name):
    fig, axes = canvas(title, subtitle, len(metrics))
    for ax, (label, values, fmt) in zip(axes, metrics):
        ax.set_title(label)
        rects = ax.bar(["0.5B", "3B"], values, color=COLORS, width=.57)
        ax.bar_label(rects, labels=[format(y, fmt) for y in values], padding=4, weight="bold")
        ax.set_ylim(0, 15 if fmt == "d" else max(values)*1.24)
        if fmt == "d":
            ax.set_yticks([0, 5, 10, 15])
        ax.margins(x=.18)
    save(fig, name)


def performance(summary):
    primary = [summary[k] for k in ("edge05", "edge3b")]
    industrial = [summary[k] for k in REVIEWED]

    def pair(data, field):
        return [x[field]["median"]/1000 if field.endswith("_ms") else
                x[field]["median"] if isinstance(x[field], dict) else x[field] for x in data]

    sub = "Dashboard route   /   128 input and 32 output tokens   /   20 steady requests per model"
    bars("Response time and token processing", sub+"   /   Medians",
         [(label, pair(primary, field), ".2f") for label, field in
          [("Client total (s)", "client_total_ms"), ("Backend TTFT (s)", "ttft_ms"),
           ("Prefill (tokens/s)", "prefill_tokens_per_second"),
           ("Decode (tokens/s)", "decode_tokens_per_second")]], "01-primary")
    costs = [("CPU s / request", "process_cpu_s_per_request", ".2f"),
             ("Peak process RSS (MiB)", "peak_rss_mib", ",.0f"),
             ("Peak cgroup (MiB)", "peak_cgroup_mib", ",.0f")]
    bars("Inference cost and memory accounting", sub,
         [(label, pair(primary, field), fmt) for label, field, fmt in costs], "02-resources")
    bars("Industrial strict matches and operating cost",
         "15 strict checks   /   Latency and process cost across 24 steady cases per model   /   Variable reply lengths",
         [("Strict hits / 15", pair(industrial, "strict_matches"), "d"),
          ("Median client (s)", pair(industrial, "client_total_ms"), ".2f")] +
         [(label, pair(industrial, field), fmt) for label, field, fmt in costs[:2]], "07-tradeoff")


def timeline(samples, blocks):
    fig, axes = canvas("Single-core activity during sequential inference",
                       "Dashboard primary blocks   /   Shading marks sampled warm-up intervals   /   Independent time scales",
                       1, 6, 2)
    fig.subplots_adjust(left=.10, hspace=.72)
    for ax, key, color in zip(axes, ("edge05", "edge3b"), COLORS):
        s = samples[key]
        for a, b in zip(s, s[1:]):
            if b["interval_kind"] == "warmup":
                ax.axvspan(a["elapsed_s"], b["elapsed_s"], color="#DDE6EF", lw=0)
        ax.step([x["elapsed_s"] for x in s], [x["process_cpu_pct"] for x in s],
                where="pre", color=color, lw=1.25)
        ax.set(xlim=(0, s[-1]["elapsed_s"]), ylim=(0, 110), yticks=[0, 50, 100],
               ylabel="CPU (%)", xlabel="Elapsed time (s)")
        ax.set_title(blocks[key][0]["profile"].upper()+"   /   20 steady requests", loc="left")
    save(fig, "03-timeline")


def sensitivity(blocks):
    fig, axes = canvas("Input length delays first response. Output length extends decoding.",
                       "Dashboard medians   /   20 requests at 128 in, 32 out   /   5 per other setting", 2, 5)
    fig.subplots_adjust(wspace=.27, bottom=.26)
    for ax, prefix, field, label, fixed in zip(axes, ("prompt", "output"),
            ("prompt_tokens", "completion_tokens"), ("Input", "Output"), ("32 output", "128 input")):
        for suffix, color in zip(("05", "3b"), COLORS):
            data = blocks["edge"+suffix]+blocks[prefix+suffix]
            levels = sorted({r[field] for r in data})
            for metric, style in (("client_total_ms", "o-"), ("ttft_ms", "s--")):
                y = [median(r[metric] for r in data if r[field] == x)/1000 for x in levels]
                ax.plot(levels, y, style, color=color, ms=5, lw=2)
        ax.set(xticks=levels, xlabel=label+" tokens", ylabel="Time (s)", ylim=(0, None))
        ax.set_title("Fixed at "+fixed+" tokens")
    fig.legend([Line2D([], [], color=c, lw=2, ls=ls, marker=mk)
                for c in COLORS for ls, mk in [("-", "o"), ("--", "s")]],
               [m.upper()+" "+f for m in MODELS for f in ("client total", "backend TTFT")],
               ncol=4, loc="lower center", bbox_to_anchor=(.5,.015))
    save(fig, "04-length")


def residuals(blocks):
    fig, axes = canvas("Timing outside the measured inference interval",
                       "128 in, 32 out   /   Each dot is one within-request difference   /   Vertical ticks show medians",
                       2, 4.7)
    fig.subplots_adjust(left=.15, wspace=.20)
    keys = ("gw05", "edge05", "gw3b", "edge3b")
    for ax, (f, g, title) in zip(axes, [("client_total_ms", "gateway_elapsed_ms", "Client minus gateway"),
                                         ("gateway_elapsed_ms", "total_latency_ms", "Gateway minus backend")]):
        ax.grid(False)
        ax.grid(axis="x", color="#DFE6ED")
        for i, key in enumerate(keys):
            vals = [x[f]-x[g] for x in blocks[key]]
            ax.scatter(vals, [i+(j-9.5)*.024 for j in range(len(vals))],
                       color=COLORS[i//2], alpha=.68, s=19, linewidth=0)
            ax.vlines(median(vals), i-.32, i+.32, color=INK, lw=2)
            ax.text(1.02, i, f"{median(vals):.1f}", va="center", transform=ax.get_yaxis_transform())
        ax.set(yticks=range(4), ylim=(3.55,-.55), xlim=(0,65), xlabel="Residual (ms)")
        ax.set_yticklabels(["0.5B   Gateway", "0.5B   Dashboard", "3B   Gateway", "3B   Dashboard"]
                           if ax is axes[0] else [""]*4)
        ax.set_title(title)
    fig.subplots_adjust(right=.945)
    save(fig, "05-residuals")


def quality(blocks):
    fig, axes = canvas("Industrial answers by question",
                       "One answer per cell   /   * Generation limit reached   /   AI-assisted rubric judgments require human review",
                       2, 6.8)
    fig.subplots_adjust(left=.16, wspace=.88, right=.965, bottom=.07)
    palette = {"Hit":"#D0EEE8", "Pass":"#D0EEE8", "Miss":"#F8DFD2",
               "Fail":"#F8DFD2", "Review":"#F9E9A7"}
    for ax, start, end, title in zip(axes, (0,15), (15,24), ("Strict matching", "Semantic rubric")):
        ax.axis("off")
        ax.set_title(title, pad=6)
        cells = []
        for i in range(start,end):
            row = []
            for k in REVIEWED:
                r = blocks[k][i]
                grade = ("Hit" if r["quality_pass"] else "Miss") if i<15 else SEMANTIC[r["profile"]][i-15]
                row.append(grade + (" *" if r["stop_type"]=="limit" else ""))
            cells.append(row)
        labels = [r["case"].replace("-", " ").replace("rul", "RUL") for r in blocks["industrial05"][start:end]]
        table = ax.table(cellText=cells, rowLabels=labels, colLabels=["0.5B", "3B"], cellLoc="center",
                         bbox=[0, 1-(end-start+1)/16, 1, (end-start+1)/16])
        for (i,j), cell in table.get_celld().items():
            cell.set_edgecolor("white")
            if j >= 0:
                cell.set_facecolor(COLORS[j] if i==0 else palette[cells[i-1][j].split()[0]])
                if i==0:
                    cell.get_text().set_color("white")
        table.auto_set_font_size(False)
        table.set_fontsize(10)
    save(fig, "06-quality")


def local_plot(stats):
    fig, axes = canvas("Local CPU scaling on Apple M5",
                       "128 in, 32 out   /   Five steady waves per setting except the four-thread reference (20)   /   Separate scales",
                       2, 6.6, 2)
    fig.subplots_adjust(left=.09, wspace=.29, hspace=.76)
    for i, profile in enumerate(MODELS):
        for j, (levels, prefix, label) in enumerate([([1,2,4,8],"threads","CPU threads"),
                                                      ([1,2,4],"concurrent","Concurrent requests")]):
            ax = axes[2*i+j]
            values = [stats[profile, "baseline" if j==0 and x==4 else f"{prefix}-{x}"]["total_latency_ms_median"]/1000
                      for x in levels]
            ax.plot(levels, values, "o-", color=COLORS[i], lw=2)
            for x,y in zip(levels, values):
                ax.annotate(f"{y:.2f}", (x,y), xytext=(5 if x==2 else 0,7),
                            textcoords="offset points", ha="center")
            ax.set(xticks=levels, xlabel=label, ylabel="Median backend (s)", ylim=(0, max(values)*1.32))
            ax.set_title(profile.upper()+("   /   One slot" if j==0 else "   /   Four slots"), loc="left")
            ax.margins(x=.09)
    save(fig, "08-local")


if __name__ == "__main__":
    plt.rcParams.update({"axes.spines.top":False, "axes.spines.right":False, "axes.spines.left":False,
                         "axes.edgecolor":"#ACBDC9", "axes.titleweight":"bold", "axes.titlepad":12,
                         "text.color":INK, "axes.labelcolor":INK, "xtick.color":INK, "ytick.color":INK,
                         "legend.frameon":False, "pdf.fonttype":42})
    stats = local_data()
    blocks, samples, summary = remote_data(GENERIC)
    ind, _, costs = remote_data(INDUSTRIAL)
    OUT.mkdir(exist_ok=True, parents=True)
    performance({**summary, **costs})
    timeline(samples, blocks)
    sensitivity(blocks)
    residuals(blocks)
    quality(ind)
    local_plot(stats)
    (OUT/"blocks.json").write_text(json.dumps({**summary, **costs}, indent=2, allow_nan=False)+"\n")
