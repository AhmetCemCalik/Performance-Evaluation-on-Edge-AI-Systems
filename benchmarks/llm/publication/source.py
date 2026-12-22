"""Private archive -> allowlisted public numbers. No inference or notebook execution."""
import hashlib
import json
import math
import re
from collections import Counter
from pathlib import Path
from statistics import mean, median, stdev

from .. import evaluation as old, transfer, remote, datasance
from ..evaluation import require, read as load
from . import STAGES, DATA, write


def predictive():
    cells = load(Path("rul_prediction_random_forest.ipynb"))["cells"]
    def field(i, pattern):
        text = "".join("".join(o["text"]) for o in cells[i]["outputs"] if o.get("name")=="stdout")
        return float(re.search(pattern+r"([\d.e+-]+)", text)[1])
    train = "".join(cells[48]["source"])
    require("test_size= 0.3" in train and "n_estimators=20" in train, "Training protocol changed")
    require("iloc[:10000]" in "".join(cells[57]["source"]), "Parity sample changed")
    n = int(field(47, r"Input features: \("))
    obj = dict(rows=n, test_rows_inferred=math.ceil(n*.3), features=int(field(47,"Number of features: ")),
               mae_h=field(50,"MAE: "), r2=field(50,"R²: "), parity_rows=10000,
               mean_abs_h=field(57,"Mean difference: "), max_abs_h=field(57,"Maximum difference: "),
               above_0_01_h=int(field(57,r"Differences > 0.01 hours: ")),
               above_1_h=int(field(57,"Differences > 1 hour: ")),
               first100_max_abs_h=field(56,"Maximum absolute difference: "))
    (DATA/"predictor.json").write_text(json.dumps(obj, indent=2)+"\n")


def timing(x):
    c,g,b,p,d = [x[k] for k in ("client_total_ms","gateway_elapsed_ms","total_latency_ms","prefill_ms","decode_ms")]
    n = x["completion_tokens"]
    require(c >= g >= b >= p+d > 0 and n > 1, "Non-additive boundaries")
    require(x["decode_rate_source"] == x["prefill_rate_source"] == "runtime", "Missing runtime timer")
    require(math.isclose(d*x["decode_tokens_per_second"]/1000, n-1) and
            math.isclose(p*x["prefill_tokens_per_second"]/1000, x["prompt_tokens"]), "Step count mismatch")
    return dict(client_ms=c, gateway_ms=g, backend_ms=b, ttft_ms=x["ttft_ms"],
                first_text_ms=x["client_first_text_ms"], prefill_ms=p, decode_ms=d, remaining_ms=c-p-d,
                client_gap_ms=c-g, gateway_gap_ms=g-b, backend_gap_ms=b-p-d, input_tokens=x["prompt_tokens"],
                output_tokens=n, prefill_tps=x["prefill_tokens_per_second"], decode_tps=x["decode_tokens_per_second"],
                ms_per_step=d/(n-1))


def summarize(rows):
    keys = list(rows[0])[list(rows[0]).index("client_ms"):]
    return dict(n=len(rows), **{k:median(x[k] for x in rows) for k in keys},
                **{"mean_"+k:mean(x[k] for x in rows) for k in ("client_ms","prefill_ms","decode_ms","remaining_ms")},
                p95_ms=sorted(x["client_ms"] for x in rows)[math.ceil(.95*len(rows))-1],
                sd_ms=stdev(x["client_ms"] for x in rows))


def capture(folder, path):
    require(path.parent == folder/"raw", f"Unexpected block location {path}")
    return transfer.verified_raw(path)


def audit():
    DATA.mkdir(exist_ok=True, parents=True)
    local = old.local_data()
    local_rows = [json.loads(line) for line in (old.LOCAL/"waves.jsonl").read_text().splitlines()]
    fields = ("profile experiment threads slots context concurrency cache_prompt target max_tokens "
              "completion_tokens_median requests waves ttft_ms_median total_latency_ms_median "
              "total_latency_ms_p95 prefill_tokens_per_second_median decode_tokens_per_second_median "
              "aggregate_tokens_per_second avg_rss_mib peak_rss_mib inference_cpu_pct_median "
              "model_load_ms_median startup_ms_median cached_tokens_median").split()
    write("local", [{k:v[k] for k in fields} for v in local.values()])
    totals = []
    def inventory(stage, rows, windows):
        phases = Counter(x["phase"] for x in rows)
        require(all(x["status"]=="completed" for x in rows), stage)
        totals.append(dict(stage=stage, attempted=len(rows), completed=len(rows), first=phases["first"],
                           warmup=phases["warmup"], measured=phases["steady"], complete_windows=windows))
    inventory("local", local_rows, 0)
    numbers, blocks, scaling, grades, trace = [], [], [], [], []
    seen, signatures = set(), {}
    for directory,stage in STAGES.items():
        folder = old.RESULTS/directory
        tasks = None
        decisions = load(folder/"semantic.json") if stage in ("relaxed","industrial") else {}
        reviews = {x["request_id"]:x for x in load(folder/"review.json")} if stage!="controlled" else {}
        saved = {v["block"]:v for v in load(folder/"resource-summary.json")}
        batch = []
        paths = sorted((folder/"raw").glob("*.jsonl"))
        for path in paths:
            raw = capture(folder,path)
            if stage=="original":
                require(hashlib.sha256(raw).hexdigest()==old.REVIEWED[path.stem], "Changed historical answers")
            rows = transfer.requests(raw,folder)
            require(len(rows)==rows[0]["planned"], f"Incomplete block {path}")
            samples = transfer.resources(capture(folder,path.with_suffix(".csv")))
            w = datasance.window(samples,rows,True)
            require(w["coverage"]=="complete" and w["scope_verified"], f"Coverage {path}")
            first = rows[0]
            profile = first["profile"]
            block = path.stem if stage=="controlled" else stage+("05" if profile=="0.5b" else profile)
            if stage!="controlled":
                tasks = remote.workload(first["experiment"],folder)
                expected = remote.FROZEN_SHA if stage=="original" else remote.RELAXED_SHA
                require(remote.digest(tasks)==expected, "Industrial workload hash mismatch")
            batch.extend(rows)
            steady = []
            for x in rows:
                require(x["request_id"] not in seen and x["runtime_build"]=="b11429-d81235049" and
                        x["gateway_arch"]=="x86_64" and not x["cache_prompt"] and
                        (x["temperature"],x["seed"],x["top_p"])==(0,42,1) and
                        x["hardware"]=="lab-test" and x["delay_s"]==3 and x["cached_tokens"]==0 and
                        x["observed_stream_tokens"]==x["completion_tokens"], "Unexpected protocol")
                seen.add(x["request_id"])
                key = (stage=="controlled", x["case"])
                sig = x["request_sha256"]
                if tasks:
                    t = tasks[x["case"]]
                    sig = remote.digest([dict(t["body"],max_tokens=None),t["expected"],t["check"]])
                require(signatures.setdefault(key,sig)==sig, "Unmatched prompt or rubric")
                ts = timing(x)
                if x["phase"]!="steady":
                    continue
                steady.append(dict(block=block, case=x["case"], stop=x["stop_type"], cap=x["max_tokens"], **ts))
                if tasks:
                    review = reviews.pop(x["request_id"])
                    require(review["answer"]==x["answer"] and review["expected"]==t["expected"]
                            and review["body"]==t["body"], "Review mismatch")
                    if t["check"]:
                        passed = remote.quality(t,x["answer"])
                        require(passed == x["quality_pass"], "Strict result differs from capture")
                        grade = "Hit" if passed else "Miss"
                    elif stage=="original":
                        grade = old.SEMANTIC[profile][int(x["case"][:2])-16]
                    else:
                        entry = decisions.pop(x["request_id"])
                        grade = entry["grade"]
                        require(grade in ("Pass","Review","Fail") and entry["reason"].strip(), "Bad judgment")
                    grades.append(dict(block=block,case=x["case"],outcome=grade,stop=x["stop_type"]))
            numbers.extend(steady)
            if stage=="controlled":
                for case in sorted({x["case"] for x in steady}):
                    group = [x for x in steady if x["case"]==case]
                    require(len({(x['input_tokens'],x['output_tokens']) for x in group})==1, "Non-fixed sweep")
                    scaling.append(dict(block=block,case=case,**summarize(group)))
            peaks = {f:max(x[f+"_bytes"] for x in samples)/2**20 for f in ("rss","container")}
            counters = {k:samples[-1][k]-samples[0][k] for k in ("oom","oom_kill","nr_throttled")}
            for k in ("process_steady_cpu_pct","process_cpu_s_per_request","process_cpu_ms_per_generated_token"):
                require(math.isclose(w[k],saved[path.stem][k]), "Resource summary changed")
            for k,v in peaks.items():
                require(v*2**20==saved[path.stem][k+"_bytes_peak"], "Memory mismatch")
            stats = summarize(steady)
            if block.startswith(("prompt","output")):
                stats = {k:v if k=="n" else None for k,v in stats.items()}
            blocks.append(dict(block=block, source=f"{directory}/raw/{path.stem}", stage=stage,
                               model=profile.upper(), route=first["location"], threads=first["threads"],
                               context=first["context"], slots=first["slots"], deadline_s=first["timeout_s"],
                               samples=len(samples), coverage=w["coverage"], pre_s=w["pre_s"], post_s=w["post_s"],
                               max_gap_s=w["max_gap_s"], active_pct=w["process_steady_cpu_pct"],
                               idle_pct=w["process_idle_cpu_pct"], cpu_s=w["process_cpu_s_per_request"],
                               cpu_ms_token=w["process_cpu_ms_per_generated_token"], rss_mib=peaks["rss"],
                               cgroup_mib=peaks["container"], **counters, **stats))
            if block in ("edge05","edge3b"):
                for x in samples[1:]:
                    trace.append(dict(block=block, end_s=round(x["elapsed_s"],3),
                                      duration_s=round(x["interval_s"],3), phase=x["interval_kind"],
                                      cpu_pct=round(x["process_cpu_pct"],5)))
        require(not reviews and not decisions, "Unmatched judgment")
        datasance.check_protocol(batch,[])
        inventory(stage,batch,len(paths))
    for name,rows in (("counts",totals),("requests",numbers),("windows",blocks),("fixed",scaling),
                      ("quality",grades),("trace",trace)):
        write(name, rows)
    predictive()
    print(totals)
