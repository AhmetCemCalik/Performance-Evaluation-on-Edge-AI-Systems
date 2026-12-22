"""Publication plots. All labels, positions and scores use the public extracts."""
from collections import Counter
from operator import itemgetter
from matplotlib.lines import Line2D

from . import style as st, read, ORDER
from .style import Page, MODELS, PHASES, QUALITY, LIGHT, MUTED, GRID, BLUE, ACCENT, WHITE, INK

FIXED = ["edge05","edge3b"]
STAGE = {"original":"Original","relaxed":"Relaxed","industrial":"Industrial"}
LABEL = ["ID","Predicted RUL","Voltage","Rotation","Pressure","Vibration","Latest error","Age unavailable",
         "Model unavailable","RUL band","Masked RUL","Masked pressure","Zero rotation","Supplied age",
         "Repeated error","Zero vs. absent","Error frequency","History scope","Bearing diagnosis","Failure time",
         "Joint trend","Operating limits","Handover","Next check"]


def datasets():
    windows = {r["block"]:r for r in read("windows")}
    cases = read("quality")
    for k in ORDER:
        rows = sorted([r for r in cases if r["block"]==k],key=itemgetter("case"))
        hits = Counter(x["outcome"] for x in rows)
        windows[k].update(rows=rows, **{g:hits[g] for g in ("Hit","Pass","Review","Fail")})
    return windows


def ident(p,y,r,detail=True):
    p.box(.16,y-.085,.055,.17,MODELS[r["model"]])
    p.text(.29,y,r["model"],bold=True)
    if detail:
        p.text(.77,y,STAGE[r["stage"]],p.size-.5)


def breakdown(db,poster):
    p=Page("01-latency","Where response time goes",
           "Dashboard route   •   128 input / 32 output tokens   •   Mean of 20 requests per model",8.1,3.22,poster)
    for x,label,color in zip((.18,2.04,3.83),("Prefill","Decode","Remaining time"),PHASES):
        p.box(x,.775,.17,.13,color,WHITE if color==PHASES[1] else "none","///" if color==PHASES[1] else None)
        p.text(x+.25,.84,label,p.size-.4)
    p.text(7.92,.84,"Client total",p.size-.4,BLUE,True,"right")
    peak=max(db[k]["mean_client_ms"] for k in FIXED)
    for i,k in enumerate(FIXED):
        r=db[k]
        y=1.26+i*.87
        p.text(.16,y,r["model"],bold=True)
        x=.83
        for key,c in zip(("prefill","decode","remaining"),PHASES):
            w=5.98*r["mean_"+key+"_ms"]/peak
            p.box(x,y-.165,w,.33,c,WHITE if key=="decode" else "none","///" if key=="decode" else None)
            x+=w
        p.text(7.93,y,f"{r['mean_client_ms']/1000:.3f} s",p.size+1,BLUE,True,"right")
        for pos,key in zip((.83,2.77,4.81),("prefill","decode","remaining")):
            p.text(pos,y+.335,f"{key.capitalize()}  {r['mean_'+key+'_ms']/1000:.3f} s",p.size-.65)
    p.text(.16,2.94,"Remaining time includes gateway, transport and client work. TTFT overlaps prefill.",p.size-.9,MUTED)
    p.save(True)


def strips(db,poster,metric):
    # Zero-based bars, one aligned numeric column and one shared scale per metric.
    perf=metric=="02-processing"
    if perf:
        fields=[("Client","s","client_ms",.001,2),("TTFT","s","ttft_ms",.001,2),
                ("Prefill","tok/s","prefill_tps",1,1),("Decode","tok/s","decode_tps",1,1),
                ("Decode","ms/step","ms_per_step",1,1)]
    else:
        fields=[("Process","RSS · MiB","rss_mib",1,0),("Cgroup","MiB","cgroup_mib",1,0),
                ("CPU","s/request","cpu_s",1,1),("CPU","ms/out tok","cpu_ms_token",1,0),
                ("Active","CPU %","active_pct",1,1)]
    if poster and perf:
        # Keep the primary comparison legible in a narrow column.
        p=Page(metric,"Token processing speed","128 in / 32 out   •   20 requests per model",4.6,4.65,True)
        for i,(label,unit,key,mul,dp) in enumerate(fields[2:]):
            y=.87+i*1.21
            p.text(.17,y,["Prefill","Decode","Time per decode step"][i]+"  ("+unit+")",color=BLUE,bold=True)
            peak=max(db[k][key] for k in FIXED)
            for j,k in enumerate(FIXED):
                a=db[k]
                v=y+.33+j*.33
                p.text(.17,v,a["model"],bold=True)
                p.box(.87,v-.085,2.67*a[key]/peak,.17,MODELS[a["model"]])
                p.text(4.39,v,f"{a[key]:.2f}",bold=True,align="right")
        p.text(.16,4.4,"Dashboard medians   •   31 decode steps",p.size-1,MUTED)
        return p.save()
    p=Page(metric, "Inference speed by workload" if perf else "CPU work and memory footprint",
           "Request medians   •   TTFT is backend-facing" if perf else
           "Sampled memory peaks   •   Bracketed CPU cost   •   100% CPU = one logical core",9.6,5.22,poster)
    width=1.52
    for j,(label,unit,key,mul,dp) in enumerate(fields):
        x=1.92+j*width
        p.text(x+.67,.86,label,color=BLUE,bold=True,align="center")
        p.text(x+.67,1.06,unit,p.size-1,MUTED,align="center")
        peak=max(db[k][key] for k in (*FIXED,*ORDER))
        for i,k in enumerate((*FIXED,*ORDER)):
            y=1.63+i*.36+(.39 if i>=2 else 0)
            r=db[k]
            if not j:
                ident(p,y,r,i>=2)
            p.box(x,y-.065,.71,.13,LIGHT)
            p.box(x,y-.065,.71*r[key]/peak,.13,MODELS[r["model"]])
            p.text(x+1.39,y,f"{r[key]*mul:,.{dp}f}",p.size-.55,align="right")
    for y,desc in ((1.34,"A    Controlled     /     128 in, 32 out     /     n = 20 each"),
                   (2.45,"B    Industrial questions     /     variable lengths     /     n = 24 each")):
        p.box(.14,y-.135,9.32,.27,LIGHT)
        p.text(.23,y,desc,p.size-1,BLUE,True)
    p.text(.16,4.96,"Original and controlled: 1 thread, 1024 context. Relaxed and industrial: 2 threads, 2048 context.",p.size-.9,MUTED)
    p.save()


def quality(db,poster):
    p=Page("06-quality","Extraction and explanation quality",
           "24 questions per configuration   •   Strict scoring and AI-assisted rubric review",8.8,4.7,poster)
    p.text(1.99,.9,"Strict hits / 15",color=BLUE,bold=True)
    p.text(5.27,.9,"Semantic outcomes / 9",color=BLUE,bold=True)
    for i,k in enumerate(ORDER):
        a=db[k]
        y=1.31+.445*i
        ident(p,y,a)
        for j in range(15):
            p.box(2+j*.155,y-.116,.131,.232,MODELS[a["model"]] if j<a["Hit"] else GRID)
        p.text(4.72,y,str(a["Hit"]),bold=True,align="right")
        x=5.27
        for key in ("Pass","Review","Fail"):
            n=a[key]
            if n:
                p.box(x,y-.16,.367*n-.015,.32,QUALITY[key])
                p.text(x+.367*n/2,y,f"{n}{key[0]}",p.size-.45,bold=True,align="center")
            x+=.367*n
    for i,key in enumerate(("Pass","Review","Fail")):
        p.box(5.27+i*1.13,3.91,.15,.15,QUALITY[key])
        p.text(5.49+i*1.13,3.98,key,p.size-.9)
    p.text(.16,4.42,"Original: 32 / 96 token caps. Relaxed and industrial: 64 / 256. Industrial uses domain instructions.",p.size-1,MUTED)
    p.save(True)


def heatmap(db):
    p=Page("07-question-matrix","Industrial evaluation by question",
           "Strict checks 01–15   /   AI-assisted rubric 16–24   /   * Output token limit reached",8.65,8.88)
    w=1.08
    for j,k in enumerate(ORDER):
        a=db[k]
        x=2+j*w
        p.box(x,.76,w-.035,.047,MODELS[a["model"]])
        p.text(x+w/2,1.05,a["model"]+"\n"+STAGE[a["stage"]],9.1,BLUE,True,"center")
        for i,row in enumerate(a["rows"]):
            y=1.48+.282*i+(.18 if i>=15 else 0)
            if not j:
                p.text(.14,y,row["case"][:2],8.5,MUTED)
                p.text(.41,y,LABEL[i],9)
            out=row["outcome"]
            p.box(x,y-.13,w-.035,.26,QUALITY[out])
            p.text(x+w/2,y,out+(" *" if row["stop"]=="limit" else ""),9,align="center")
    p.text(.16,8.55,"Original: 1 thread, 32 / 96 caps. Relaxed and industrial: 2 threads, 64 / 256. Review is unresolved.",9,MUTED)
    p.save()


def trade(db,poster):
    p=Page("09-quality-cost","Industrial answer quality versus "+("response time" if poster else "cost"),
           "24 industrial cases   •   Separate strict and semantic scores   •   One answer per case",9.2,4.65 if poster else 8.06,poster)
    markers={"original":"o","relaxed":"s","industrial":"^"}
    for i in range(2 if poster else 4):
        j=i%2
        metric,top=("Pass",9) if j else ("Hit",15)
        x,y=.44+j*4.54,3.4*(i//2)
        p.text(x,.93+y,"ABCD"[i]+("   Semantic passes / 9" if j else "   Strict hits / 15"),color=BLUE,bold=True)
        ax=p.axis(x,1.22+y,3.9,2.22)
        ax.set(ylim=(-.6,top+.9),xlim=(0,59 if i<2 else 132),
               xticks=range(0,60,10) if i<2 else range(0,121,20),yticks=range(0,top+1,3))
        ax.set_xlabel("Median client latency (s)" if i<2 else "Mean CPU seconds per request",fontsize=p.size*st.SCALE)
        for k in ORDER:
            a=db[k]
            marker=markers[a["stage"]]
            X,Y=a["client_ms"]/1000 if i<2 else a["cpu_s"],a[metric]
            ax.plot(X,Y,marker,ms=8*st.SCALE,color=MODELS[a["model"]])
            dy=-16 if not j and k in ("relaxed7b","industrial3b") else 10
            dx=0
            if i==2 and k in ("original3b","relaxed3b"):
                dx=-6 if k=="original3b" else 6
            ax.annotate(a["model"],(X,Y),xytext=(dx*st.SCALE,dy*st.SCALE),textcoords="offset points",
                        ha="center",fontsize=(p.size-1)*st.SCALE,weight="bold")
    for i,(key,marker) in enumerate(markers.items()):
        x=.47+1.31*i
        p.fig.add_artist(Line2D([x/p.w],[.31/p.h],marker=marker,ms=7*st.SCALE,
                                color=INK,transform=p.fig.transFigure))
        p.text(x+.16,p.h-.31,STAGE[key],p.size-.6)
    p.text(8.95,p.h-.31,"AI-assisted rubric   •   Reviews counted separately",p.size-1,MUTED,align="right")
    p.save(True)


def prompt(db,poster):
    p=Page("08-instructions","What changed with domain instructions?",
           "Same 24 cases   •   2 threads, 2048 context, 64 / 256 caps   •   Development workload",8.5,4.72,poster)
    fields=[("Strict hits / 15","Hit",1,0),("Semantic passes / 9","Pass",1,0),
            ("Input tokens","input_tokens",1,1),("Backend TTFT (s)","ttft_ms",.001,2),
            ("Client total (s)","client_ms",.001,2),("Decode (tok/s)","decode_tps",1,2),
            ("CPU seconds / request","cpu_s",1,2),("Peak RSS (MiB)","rss_mib",1,0)]
    for j,m in enumerate(("3b","7b")):
        left=2.17+j*3.15
        a,b=db["relaxed"+m],db["industrial"+m]
        p.box(left,.755,.08,.17,MODELS[a["model"]])
        p.text(left+.16,.84,m.upper()+"    Generic  →  Industrial",color=BLUE,bold=True)
        for i,(name,k,mul,dp) in enumerate(fields):
            y=1.27+i*.39
            if not j:
                p.text(.16,y,name,p.size-.5)
            v,u=a[k]*mul,b[k]*mul
            peak=max(db[stage+model][k]*mul for stage in ("relaxed","industrial") for model in ("3b","7b"))
            p.text(left+.58,y,f"{v:,.{dp}f}",p.size-.6,align="right")
            p.text(left+.75,y,"→",color=MUTED,align="center")
            p.text(left+1.46,y,f"{u:,.{dp}f}",p.size-.6,bold=True,align="right")
            x=left+1.64
            p.box(x,y-.012,1.19,.024,GRID)
            p.box(x+1.19*min(v,u)/peak,y-.017,1.19*abs(u-v)/peak,.034,MODELS[a["model"]])
            p.box(x+1.19*v/peak-.044,y-.044,.088,.088,WHITE,MODELS[a["model"]])
            p.box(x+1.19*u/peak-.026,y-.026,.052,.052,MODELS[a["model"]])
    p.text(.16,4.45,"Open = generic, filled = industrial. Within-row scales. Timing and token medians. AI-assisted semantic review.",p.size-1.3,MUTED)
    p.save()
