"""Crossed paired summaries with failure-aware coverage and origin tails."""
from pathlib import Path
import tempfile
import sys
import numpy as np
from research.phase45.audit import (ROOT,REGIMES,SEEDS,ORIGINS,LEARNED,RULES,load,read,
    save,digest,require,export,METRICS)

ROAD = ("delay","tail","entry","entry95","burden","pending","unfinished","completion","stopped_area")
COMPLETE = set(METRICS[:5])|{"delay","tail"}


def stats(x):
    rng = np.random.default_rng(4300)
    n,m = x.shape
    seeds = rng.integers(n,size=(5000,n,1))
    traces = rng.integers(m,size=(5000,1,m))
    draws = x[seeds,traces].mean(axis=(1,2))
    return dict(diff=float(x.mean()),lo=float(np.percentile(draws,2.5)),hi=float(np.percentile(draws,97.5)),
        higher=int((x>1e-7).sum()),lower=int((x< -1e-7).sum()),max_delta=float(x.max()),
        trace_means_higher=int((x.mean(axis=0)>1e-7).sum()),seeds_higher=int((x.mean(axis=1)>1e-7).sum()))


def main(src):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="report45-"))
    print(dest,flush=True)
    audit = read(src/"audit.json")
    require(all(digest(src/f)==h for f,h in audit["hashes"].items()),"Audit hashes")
    runs,roads = load(src/"runs.csv"),load(src/"origins.csv")
    summaries,paired,checks = [],[],[]
    for panel in REGIMES:
        net = [r for r in runs if r["panel"]==panel]
        traces = sorted({r["trace"] for r in net})
        common = [t for t in traces if all(r["failed"]=="0" for r in net if r["trace"]==t)]
        require(len(traces)==8 and common,"Coverage")
        for arm in LEARNED+RULES:
            rows = [r for r in net if r["arm"]==arm]
            summaries.append(dict(panel=panel,arm=arm,n=len(rows),common=len(common),
                failures=sum(int(r["failed"]) for r in rows),unfinished_total=sum(int(r["unfinished"]) for r in rows),
                changes=sum(int(r["changes"]) for r in rows),affected=sum(int(r["changes"])>0 for r in rows),
                **{k:float(np.mean([float(r[k]) for r in rows if k not in COMPLETE or r["trace"] in common]))
                   for k in METRICS}))
        for origin in ("network",*ORIGINS):
            sample = net if origin=="network" else [r for r in roads if r["panel"]==panel and r["origin"]==origin]
            table = {(r["arm"],r["seed"],r["trace"]):r for r in sample}
            def matrix(arm,key,ids):
                return np.array([[float(table[arm,str(s) if arm in LEARNED else "0",t][key])
                                 for t in ids] for s in SEEDS])
            for key in (METRICS if origin=="network" else ROAD):
                ids = common if key in COMPLETE else traces
                comparisons = [("combined",ref) for ref in ("B","guard","demand","pending",*RULES)]
                for arm,ref in comparisons+[(k,"B") for k in ("guard","demand","pending")]:
                    x,y = matrix(arm,key,ids),matrix(ref,key,ids)
                    paired.append(dict(panel=panel,origin=origin,arm=arm,ref=ref,metric=key,traces=len(ids),
                        level=float(x.mean()),reference=float(y.mean()),**stats(x-y)))
            if origin not in ("network","-E2","-E3"):
                continue
            key = "mean_delay_s" if origin=="network" else "delay"
            for t in traces:
                for s in SEEDS:
                    x,y = [table[k,str(s),t] for k in ("combined","B")]
                    checks.append(dict(panel=panel,trace=t,seed=s,origin=origin,
                        combined_unfinished=x["unfinished"],B_unfinished=y["unfinished"],
                        delta=float(x[key])-float(y[key]) if x[key] and y[key] else None,
                        outstanding_delta=float(x["burden"])-float(y["burden"])))
    export(dest/"summary.csv",summaries)
    export(dest/"paired.csv",paired)
    export(dest/"sensitivity.csv",checks)
    save(dest/"report.json",dict(code=digest(Path(__file__)),source=digest(src/"audit.json")))


if __name__=="__main__":
    main(Path(sys.argv[1]))
