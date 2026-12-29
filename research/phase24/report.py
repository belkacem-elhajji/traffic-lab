"""Quality and availability of matched starts. No optimization or model selection."""
from collections import Counter
import csv
from pathlib import Path
import tempfile
import sys
import numpy as np
from research.baseline import digest
from research.evaluate import save
from research.phase9.report import read_rows,grouped
from research.phase13.replay import RUN
from research.phase18.core import assess,resample
from research.phase23.core import CONFIG
from research.phase24.loader import verify,pairs,batches,fold
from research.reporting.phase5 import require,read,export,METRICS


def describe(rows):
    for group in ("all","light","regime","phase","age","group","fold"):
        for key,g in grouped(rows,[] if group=="all" else [group]):
            for name in (*CONFIG,"greedy","pressure","actuated","fixed30","fixed42"):
                acc,loss = zip(*(assess(x["delay"],x[name]) for x in g))
                valid = [x for x in acc if x is not None]
                lo,hi = np.percentile(resample(g)@np.asarray(loss),[2.5,97.5])
                yield dict(group=group,level=key.get(group,"all"),pairs=len(g),method=name,
                           traces=len({x["trace"] for x in g}),switch_better=sum(x["delay"]<0 for x in g),
                           accuracy=np.mean(valid) if valid else None,excess=np.mean(loss),low=lo,high=hi)


def main(src):
    dest = Path(tempfile.mkdtemp(dir=RUN,prefix="quality24-"))
    print(dest,flush=True)
    windows = verify(src)
    data = list(pairs(src))
    require(len(data)*2*len(CONFIG)==windows,"Round trip")
    for f in range(5):
        sets = [{r["trace"] for r in pairs(src,leave_out=f,held=held)} for held in (False,True)]
        require(not sets[0]&sets[1] and sets[0]|sets[1]=={r["trace"] for r in data},"Leakage")
    rows,scales,performance = [],[],[]
    for x in data:
        h,s = x["branches"]
        r = {k:x[k] for k in ("key","trace","regime","light","phase","age","group","t","stopped")}
        r.update(delay=s["delay"]-h["delay"],fold=fold(x["trace"]),fixed30=1,
                 fixed42=1 if x["age"]>=42 else -1)
        for k in ("greedy","pressure","actuated"):
            r[k] = 2*x[k]-1
        for k in CONFIG:
            r[k] = s["windows"][k]["reward"]-h["windows"][k]["reward"]
        rows.append(r)
    for k in CONFIG:
        for j in (None,"J1","J2"):
            samples = [x for pair in batches(src,variant=k,light=j) for x in pair]
            v = np.array([x["reward"] for x in samples])
            rms = np.sqrt(np.mean(v**2))
            if k=="original" and j is None:
                base = rms
            scales.append(dict(arm=k,light=j or "all",n=len(v),mean_abs=-v.mean(),p95_abs=np.percentile(-v,95),
                rms=rms,divisor_vs_global_original=rms/base,
                terminal=sum(x["terminal"] for x in samples),
                full=sum(x["seconds"]>=CONFIG[k][2] for x in samples),
                elapsed=np.mean([x["seconds"] for x in samples]),
                intermediate=np.mean([x["intermediate"] for x in samples])))
    logs = read_rows(src/"service.csv")
    for label,g in grouped(logs,["action","regime"]):
        r = dict(**label,n=len(g),failed=sum(x["status"]!="ok" for x in g))
        for field in (*METRICS,"mean_green_s","at_cap_pct","teleports","collision_samples"):
            vals = [x[field] for x in g]
            r[field] = None if None in vals else np.mean(vals)
        performance.append(r)
    transfer = []
    active = [x for x in logs if x.get("free") is not None]
    for k in active[0]:
        if k.startswith(("15A_","15C_","15D_","17balanced_")):
            total = sum(x["free"] for x in active)
            diff = sum(x[k] for x in active)
            transfer.append(dict(policy=k,choices=int(total),disagreements=int(diff),
                rate=diff/total,identical_branches=sum(x[k]==0 for x in active),n=len(active)))
    export(dest/"transfer.csv",transfer)
    export(dest/"decisions.csv",rows)
    export(dest/"agreement.csv",list(describe(rows)))
    export(dest/"scale.csv",scales)
    export(dest/"service.csv",performance)
    require(len({x["snapshot"] for x in data})==len(rows),"Duplicate physical start")
    save(dest/"audit.json",dict(code=digest(Path(__file__)),manifest=digest(src/"manifest.json"),
        loader=digest(Path(__file__).with_name("loader.py")),windows=windows,accepted=len(rows),
        traces=len({x["trace"] for x in rows}),unique_inputs=len({(x["light"],tuple(x["state"])) for x in data}),
        unique_delays=len({x["delay"] for x in rows}),choices=int(sum(x["free"] for x in active)),
        switches=int(sum(x["switches"] for x in active)),groups=Counter(x["group"] for x in rows),
        ages=Counter(x["age"] for x in rows),stop_range=[min(x["stopped"] for x in data),max(x["stopped"] for x in data)],
        counts=Counter(x["light"] for x in rows),fallback=sum(x["group"]!="close" or x["stopped"]<(1 if x["regime"]=="light" else 10) for x in rows)))


if __name__=="__main__":
    main(Path(sys.argv[1]))
