"""Paired controlled settings and process-counter traces."""
from itertools import groupby

from . import read, style as st
from .style import Page, BLUE, MODELS, MUTED, GRID, LIGHT, INK
from .figures import FIXED


def line(a, model, x, y):
    a.plot(x,y,"o-" if model=="0.5B" else "s--", color=MODELS[model],
           ms=5.3*st.SCALE,lw=1.65*st.SCALE)
    a.set_xticks(x)
    a.set_ylim(bottom=0, top=max(a.get_ylim()[1],max(y)*1.12))


def legend(p):
    for i,model in enumerate(("0.5B","3B")):
        x=p.w-2.3+1.1*i
        a=p.fig.add_axes([x/p.w,1-.32/p.h,.37/p.w,.18/p.h])
        a.set_axis_off()
        a.plot([0,1],[0,0],"-" if not i else "--",color=MODELS[model],lw=1.6*st.SCALE)
        a.plot(.5,0,"s" if i else "o",color=MODELS[model],ms=5*st.SCALE)
        a.set(xlim=(0,1),ylim=(-1,1))
        p.text(x+.45,.23,model,p.size-.4,bold=True)


def scaling(poster):
    fixed=read("fixed")
    p=Page("04-scaling","Response to token length",
           "Dashboard medians   •   1 thread, 1024 context   •   20 baseline requests, 5 per additional point",
           8.8,5.81 if poster else 8.08,poster)
    legend(p)
    panels=[("A   TTFT (s)","ttft_ms",.001),("B   Client total (s)","client_ms",.001),
            ("C   Prefill (tokens/s)","prefill_tps",1),("D   Decode (tokens/s)","decode_tps",1)]
    if not poster:
        panels.extend([("E   Decode (tokens/s)","decode_tps",1),("F   TTFT (s)","ttft_ms",.001)])
    for i,(label,k,f) in enumerate(panels):
        out=i%2
        x,y=.56+out*4.37,.87+2.27*(i//2)
        p.text(x,y,label,color=BLUE,bold=True)
        a=p.axis(x,y+.25,3.56,1.40)
        for model,suf in zip(("0.5B","3B"),("05","3b")):
            key="output_tokens" if out else "input_tokens"
            data=sorted([r for r in fixed if r["block"] in ("edge"+suf,("output" if out else "prompt")+suf)],
                        key=lambda r:r[key])
            line(a,model,[r[key] for r in data],[r[k]*f for r in data])
        if i>=len(panels)-2:
            a.set_xlabel(["Input tokens  ·  32 out","Output tokens  ·  128 in"][out],fontsize=p.size*st.SCALE)
    p.text(.16,p.h-.24,"Each marker is a tested length. Lines connect observed medians only.",p.size-1,MUTED)
    p.save()


def routes(db,poster):
    p=Page("05-routes","Timing across agents",
           "128 in / 32 out   •   20 requests per route and model",5.68,4.21 if poster else 5.83,poster)
    points=read("requests")
    for x,name in zip((2.27,3.76,5.42),("Client − gateway","Gateway − backend","Backend")):
        p.text(x,.91,name, p.size-1.1,BLUE,True,"center" if x!=5.42 else "right")
    for i,suf in enumerate(("05","3b")):
        local,edge=db["gw"+suf],db["edge"+suf]
        y=1.24+i*(1.22 if poster else 2.02)
        p.box(.15,y-.14,5.38,.28,LIGHT)
        p.box(.15,y-.14,.055,.28,MODELS[local["model"]])
        p.text(.28,y,local["model"],bold=True)
        delta=edge["client_ms"]-local["client_ms"]
        p.text(5.42,y,f"Client median change   {delta:+.1f} ms   ({100*delta/local['client_ms']:+.2f}%)",
               p.size-1,BLUE,True,"right")
        for j,row in enumerate((local,edge)):
            yy=y+.34+.36*j
            p.text(.22,yy,("Gateway","Dashboard")[j],p.size-.6)
            for x,metric in zip((2.27,3.76),("client_gap_ms","gateway_gap_ms")):
                v=row[metric]
                p.box(x-.68,yy-.064,.49,.128,GRID)
                p.box(x-.68,yy-.064,.49*v/65,.128,MODELS[row["model"]])
                p.text(x+.57,yy,f"{v:.2f} ms",p.size-.65,align="right")
            p.text(5.42,yy,f"{row['backend_ms']/1000:.3f} s",p.size-.6,align="right")
        if not poster:
            p.text(.22,y+1.24,"Client gap\nsamples (ms)",8.6,MUTED)
            a=p.axis(1.63,y+.97,3.72,.55)
            a.grid(axis="x")
            a.set(xlim=(0,90),xticks=range(0,91,15),yticks=[],ylim=(-.5,1.5))
            for j,r in enumerate((local,edge)):
                v=[q["client_gap_ms"] for q in points if q["block"]==r["block"]]
                assert min(v)>=0 and max(v)<=90
                a.plot(v,[1-j]*len(v),"o" if not j else "s",ms=5*st.SCALE,
                       color=MODELS[r["model"]],alpha=.45)
    p.text(.16,p.h-.47,"Within-request differences, then medians. Includes software time.",p.size-1,MUTED)
    p.text(.16,p.h-.24,"Separate runs. Backend includes prompt processing and decode.",p.size-1,MUTED)
    p.save()


def local():
    data=read("local")
    p=Page("10-local","Local CPU scaling on Apple M5",
           "128 in / 32 out   •   Backend time per request, generation speed and sampled process memory",9.45,5.95)
    legend(p)
    for i in range(2):
        choices=["concurrent-1","concurrent-2","concurrent-4"] if i else ["threads-1","threads-2","baseline","threads-8"]
        values=[1,2,4] if i else [1,2,4,8]
        y=.86+i*2.39
        p.box(.15,y-.14,9.15,.28,LIGHT)
        p.text(.25,y,["A    CPU threads    /    4096 context, 1 slot, sequential",
                      "B    Concurrent requests    /    8192 context, 4 slots, 4 threads"][i],color=BLUE,bold=True)
        for j,(label,k,f) in enumerate([("Backend (s)","total_latency_ms_median",.001),
                ("Aggregate (tok/s)","aggregate_tokens_per_second",1) if i else
                ("Decode (tok/s)","decode_tokens_per_second_median",1),("Peak RSS (GiB)","peak_rss_mib",1/1024)]):
            x=.51+j*3.11
            p.text(x,y+.39,label,p.size-.4,BLUE,True)
            a=p.axis(x,y+.6,2.52,1.29)
            for m in ("0.5B","3B"):
                rows={r["experiment"]:r for r in data if r["profile"]==m.lower()}
                line(a,m,values,[rows[kind][k]*f for kind in choices])
    p.text(.16,5.68,"Medians except peaks and aggregate tokens per wave-second. Five waves per setting, 20 for A at 4 threads.",9,MUTED)
    p.save()


def timeline(db):
    p=Page("11-activity","CPU activity during sequential inference",
           "Dashboard, 128 in / 32 out   •   2 warm-ups + 20 measured per block   •   100% = one logical core",9.4,5.59)
    data=read("trace")
    fills={"warmup":"#F6E3AA","steady":"#D7E5F6","idle":"#C4E5D9","other":"#FFFFFF"}
    for i,(kind,name) in enumerate(zip(fills,("Warm-up","Measured","Idle reference","Pacing, margins or boundary"))):
        x=.17+1.76*i
        p.box(x,.746,.18,.15,fills[kind],MUTED,"///" if not i else None)
        p.text(x+.28,.825,name,9)
    for i,key in enumerate(FIXED):
        row=db[key]
        s=[r for r in data if r["block"]==key]
        y=1.21+i*1.94
        p.text(.17,y,["A    ","B    "][i]+row["model"]+"   ·   process CPU (%)",color=BLUE,bold=True)
        p.text(9.11,y,f"Active mean   {row['active_pct']:.1f}%",p.size-.4,MUTED,align="right")
        a=p.axis(.56,y+.24,8.52,1.26)
        start=s[0]["end_s"]-s[0]["duration_s"]
        for kind,intervals in groupby(s,key=lambda r:r["phase"]):
            end=list(intervals)[-1]["end_s"]
            if kind!="other":
                a.axvspan(start,end,color=fills[kind],lw=0)
                if kind=="warmup":
                    a.axvspan(start,end,facecolor="none",hatch="///",edgecolor=MUTED,lw=0)
            start=end
        times=[r["end_s"] for r in s]
        cpu=[r["cpu_pct"] for r in s]
        a.step([times[0]-s[0]["duration_s"]]+times,[cpu[0]]+cpu,where="pre",
               color=MODELS[row["model"]],lw=1.12*st.SCALE)
        a.set(xticks=range(0,int(times[-1])+1,25 if i==0 else 60),
              xlim=(0,times[-1]),yticks=[0,50,100],ylim=(-4,max(cpu)+7))
        if i:
            a.set_xlabel("Sampler elapsed time (s)   ·   independent clocks",fontsize=p.size*st.SCALE)
    p.text(.16,5.36,"Shading marks fully contained intervals. Different time scales. The short idle references flank each block.",8.8,MUTED)
    p.save()
