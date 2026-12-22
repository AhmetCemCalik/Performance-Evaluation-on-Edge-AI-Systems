"""Render the same formatted values to editable CSV and vector or raster tables."""
import json

from . import DATA, ORDER, ROOT, write, read
from .figures import STAGE
from .style import Page, BLUE, MUTED, WHITE, LIGHT, GRID, INK


def table(key,title,subtitle,headers,widths,rows,notes,poster=False,left=(0,),root=ROOT):
    columns=headers.split("|")
    assert len(columns)==len(widths) and all(len(r)==len(widths) for r in rows)
    write(key+("-poster" if poster else ""),[dict(zip((s.replace("\n"," ") for s in columns),r)) for r in rows],
          root/"data")
    step=.365 if poster else .323
    bottom=1.23+step*len(rows)
    p=Page(key,title,subtitle,sum(widths)+.3,bottom+.23+.219*len(notes),poster,"tables",root)
    size=p.size-.48
    for i,row in enumerate([columns]+rows):
        top=.71 if not i else 1.23+(i-1)*step
        h=step if i else .52
        p.box(.15,top,sum(widths),h,BLUE if not i else WHITE if i%2 else LIGHT)
        x=.15
        for j,(v,w) in enumerate(zip(row,widths)):
            pos,align=(x+.084,"left") if j in left else (x+w-.084,"right")
            p.text(pos,top+h/2,str(v),size if i else size-.49,WHITE if not i else INK,
                   not i or j==0,align)
            x+=w
    p.box(.15,bottom,sum(widths),.011,GRID)
    for i,line in enumerate(notes):
        p.text(.16,bottom+.216+i*.219,line,p.size-1.25,MUTED)
    p.save()


def configurations(db):
    rows=[]
    for m in ("0.5b","3b"):
        local=[r for r in read("local") if r["profile"]==m]
        rows.append(["Local sweep",m.upper(),"Generic","1–8","2048–8192","1, 4","32–256",
                     sum(r["requests"] for r in local)])
    for m in ("0.5B","3B"):
        count=sum(r["n"] for r in db.values() if r["model"]==m and r["stage"]=="controlled")
        rows.append(["Edge controlled",m,"Generic","1","1024","1","32–128",count])
    for k in ORDER:
        r=db[k]
        rows.append([STAGE[r["stage"]],r["model"],"Industrial" if r["stage"]=="industrial" else "Generic",
                    r["threads"],r["context"],r["slots"],"32 / 96" if r["stage"]=="original" else "64 / 256",r["n"]])
    table("t1-settings","Experimental configurations",
          "Qwen2.5 Instruct   •   Q4_K_M GGUF   •   CPU only   •   llama.cpp b11429",
          "Experiment|Model|System\nprompt|Threads|Context\n(tokens)|Slots|Output cap\n(tokens)|Steady\nrequests",
          [1.47,.8,1.1,.85,1.15,.7,1.15,.93],rows,
          ["Local on Apple M5. All other rows on Datasance. Edge controlled includes five pilot requests per model.",
           "Cache off except local prefix reuse. Industrial task caps show strict / semantic limits. Ranges cover discrete settings."],
          left=(0,1,2))


def controlled(db):
    rows=[]
    for m in ("05","3b"):
        for loc in ("gw","edge"):
            r=db[loc+m]
            rows.append([r["model"],r["route"].capitalize(),*[f"{r[k]/1000:.3f}" for k in
                        ("client_ms","p95_ms","backend_ms","ttft_ms")],*[f"{r[k]:.2f}" for k in
                        ("prefill_tps","decode_tps","ms_per_step")]])
    table("t2-controlled","Controlled response times and token rates",
          "128 input tokens, 32 generated   •   20 requests per row   •   1 thread, 1024 context",
          "Model|Client\nlocation|Client\n(s)|Client\np95 (s)|Backend\n(s)|TTFT\n(s)|Prefill\n(tok/s)|Decode\n(tok/s)|Decode\n(ms/step)",
          [.73,1.17,.8,.87,.95,.86,.88,.88,1.01],rows,
          ["Request medians unless marked. Nearest-rank p95. TTFT starts at backend submission. Each response has 31 decode steps."],left=(0,1))


def industrial(db,poster):
    rows=[]
    for k in ORDER:
        r=db[k]
        label=r["model"]+"  "+STAGE[r["stage"]]
        row=[label,r["Hit"]," / ".join(str(r[g]) for g in ("Pass","Review","Fail")),f"{r['client_ms']/1000:.2f}"]
        if not poster:
            row.extend([f"{r['ttft_ms']/1000:.2f}",f"{r['decode_tps']:.2f}"])
        row.extend([f"{r['cpu_s']:.2f}", f"{r['rss_mib']:.1f}"])
        if not poster:
            row.append(f"{r['cgroup_mib']:.1f}")
        rows.append(row)
    fields="Configuration|Hits\n/ 15|P / R / F\n/ 9|Client\n(s)|"
    extra="" if poster else "TTFT\n(s)|Decode\n(tok/s)|"
    table("t3-industrial","Industrial model comparison",
          "24 questions per row   •   Strict hits and AI-assisted semantic review",
          fields+extra+"CPU\n(s/req)|RSS\n(MiB)"+("" if poster else "|Cgroup\n(MiB)"),
          [1.65,.64,.96,.8]+([] if poster else [.81,.88])+[.87,.95]+([] if poster else [1.0]),rows,
          ["P / R / F = Pass / Review / Fail. Request medians, mean CPU cost, peak memory.",
           "Original uses 1 thread. Relaxed and industrial use 2 threads and higher caps."],poster)


def changes(db):
    rows=[]
    for name,key,f,d in [("Strict hits / 15","Hit",1,0),("Pass / 9","Pass",1,0),("Review / 9","Review",1,0),
                         ("Fail / 9","Fail",1,0),("Input tokens","input_tokens",1,1),("Output tokens","output_tokens",1,1),
                         ("Prefill (s)","prefill_ms",.001,2),("TTFT (s)","ttft_ms",.001,2),
                         ("Client total (s)","client_ms",.001,2),("Decode (tok/s)","decode_tps",1,2),
                         ("CPU (s/request)","cpu_s",1,2),("Peak RSS (MiB)","rss_mib",1,1),
                         ("Peak cgroup (MiB)","cgroup_mib",1,1)]:
        row=[name]
        for m in ("3b","7b"):
            a,b=[db[s+m][key]*f for s in ("relaxed","industrial")]
            row.extend([f"{a:.{d}f}",f"{b:.{d}f}",f"{b-a:+.{d}f}" if b!=a else "0"])
        rows.append(row)
    table("t4-prompt","Effect of changing the system prompt",
          "Matched development workload   •   24 questions   •   2 threads, 2048 context, 64 / 256 caps",
          "Measure|3B\nGeneric|3B\nIndustrial|3B\nChange|7B\nGeneric|7B\nIndustrial|7B\nChange",
          [1.85,1,1.07,.97,1,1.07,.97],rows,
          ["Change = industrial minus relaxed generic, before rounding. Medians except counts, mean CPU cost and peaks.",
           "AI-assisted semantic judgments. The instructions were developed after inspecting failures on these questions."])


def coverage(db):
    rows=[]
    for prefix,label in [("pilot","Pilots"),("gw","Gateway"),("edge","Dashboard"),("prompt","Input length"),
                         ("output","Output length"),("original","Original"),("relaxed","Relaxed"),("industrial","Industrial")]:
        block=[v for k,v in db.items() if k.startswith(prefix)]
        rows.append([label, " / ".join(r["model"] for r in block), block[0]["threads"],sum(r["n"] for r in block),
                     sum(r["coverage"]=="complete" for r in block),sum(r["samples"] for r in block),
                     " / ".join(f"{r['active_pct']:.1f}" for r in block),
                     int(sum(r["oom"] for r in block)),int(sum(r["oom_kill"] for r in block))])
    table("t5-coverage","Resource coverage on Datasance",
          "x86-64   •   One CPU-only slot   •   Process counters and cgroup v2   •   500 ms target interval",
          "Block|Models|Threads|Steady\nrequests|Valid\nwindows|Samples|Active CPU\n(%) by model|OOM|Kills",
          [1.31,1.15,.78,.89,.9,.96,1.4,.63,.62],rows,
          ["CPU is time-weighted inside measured requests. 100% = one logical core. Samples include margins and warm-ups.",
           "Local Apple M5 (10 logical CPUs, 24 GiB) used wave sampling. No equivalent cgroup or OOM series."],left=(0,1))


def predictor(poster):
    v=json.loads((DATA/"predictor.json").read_text())
    rows=[["Forest vs. target","MAE",f"{v['mae_h']:.2f} h"],["Forest vs. target","R²",f"{v['r2']:.4f}"],
          ["ONNX vs. forest","Mean absolute gap",f"{v['mean_abs_h']:.2e} h"],
          ["ONNX vs. forest","Max absolute gap",f"{v['max_abs_h']:.2e} h"],
          ["ONNX vs. forest","Gap > 0.01 h",f"{v['above_0_01_h']} / {v['parity_rows']:,}"]]
    table("t6-predictor","Remaining useful life",
          f"{v['features']} features   •   Random forest   •   30% random test split",
          "Comparison|Measure|Result",[1.63,1.78,1.24],rows,
          [f"Test size ≈ {v['test_rows_inferred']:,} rows. First {v['parity_rows']:,} used for export checks.",
           "Export agreement measures numerical consistency only."],poster,left=(0,1))


def cache():
    rows=[]
    data=read("local")
    for m in ("0.5b","3b"):
        for exp in ("prefix-fresh","prefix-reuse"):
            r=next(r for r in data if r["experiment"]==exp and r["profile"]==m)
            rows.append([m.upper(),exp.split("-")[1].capitalize(),r["cached_tokens_median"],
                         *[f"{r[k]:.1f}" for k in ("ttft_ms_median","total_latency_ms_median","peak_rss_mib")]])
    table("t7-cache","Local prefix reuse",
          "Apple M5   •   512 in / 32 out   •   4 threads, 4096 context   •   5 requests per row",
          "Model|Prefix|Cached\ntokens|TTFT\n(ms)|Backend\n(ms)|Peak RSS\n(MiB)",[.83,1,1.08,1.12,1.15,1.19],rows,
          ["Medians except peak memory. The deployed comparisons used no prompt cache."],left=(0,1))


def local_lengths():
    rows=[]
    data=read("local")
    for exp in ("baseline","context-2048","context-8192","prompt-512","prompt-1024","prompt-2048",
                "output-128","output-256"):
        for m in ("0.5b","3b"):
            r=next(r for r in data if r["experiment"]==exp and r["profile"]==m)
            rows.append([m.upper(),r["context"],r["target"],r["max_tokens"],int(r["completion_tokens_median"]),
                         r["requests"],f"{r['ttft_ms_median']/1000:.3f}",
                         f"{r['total_latency_ms_median']/1000:.3f}",f"{r['peak_rss_mib']:.1f}"])
    table("t8-local-lengths","Local context capacity and token lengths",
          "Apple M5   •   4 CPU threads, 1 slot, no cache   •   One setting changes relative to the first pair",
          "Model|Context\n(tokens)|Input\ntokens|Output\ncap|Actual\noutput|Steady\nrequests|TTFT\n(s)|Backend\n(s)|Peak RSS\n(MiB)",
          [.77,.96,.82,.83,.81,.95,.84,1.03,1.05],rows,
          ["Actual output and times are request medians. The 0.5B model stopped early at the largest cap.",
           "A larger context reserves more capacity. Longer inputs use more of that capacity during prefill."])


def render(db):
    configurations(db)
    controlled(db)
    changes(db)
    coverage(db)
    cache()
    local_lengths()
    for poster in (False,True):
        industrial(db,poster)
        predictor(poster)
