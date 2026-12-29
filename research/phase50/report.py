"""Crossed seed and trace resampling, common completions and all-trace burden."""
from pathlib import Path
import tempfile,sys
import numpy as np
from research.phase45.report import stats
from research.phase50.final import ROOT,read,save,digest,require,SEEDS,BASE,ARMS
from research.phase48.audit import export,load,ORIGINS
from research.demand import REGIMES


def common(rows):
    return sorted(t for t in {r["trace"] for r in rows} if
                  all(int(r["failed"])==0 for r in rows if r["trace"]==t))


def main(src):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="report50-"))
    print(dest,flush=True)
    require(all(digest(src/f)==h for f,h in read(src/"audit.json")["hashes"].items()),"Evidence")
    runs,origins = load(src/"runs.csv"),load(src/"origins.csv")
    summary,paired,seeds,matched = [],[],[],[]
    for panel in REGIMES:
        net = [r for r in runs if r["split"]=="test" and r["regime"]==panel]
        traces = sorted({r["trace"] for r in net})
        complete = common(net)
        require(len(traces)==8 and len(net)==160,"Panel")
        for origin in ("network",*ORIGINS):
            rows = net if origin=="network" else [r for r in origins if r["split"]=="test"
                and r["regime"]==panel and r["origin"]==origin]
            table = {(r["arm"],r["seed"],r["trace"]):r for r in rows}
            require(len(table)==160,"Uniqueness")
            metrics = ["delay","tail","burden","entry","completion","failed","unfinished","pending"]
            if origin=="network":
                metrics.extend(["queue","stopped"])
            for arm in (*ARMS,*BASE):
                subset = [r for r in rows if r["arm"]==arm]
                summary.append(dict(regime=panel,origin=origin,arm=arm,n=len(subset),common=len(complete),
                    failures=sum(int(r["failed"]) for r in subset),missing=sum(int(r["unfinished"]) for r in subset),
                    **{k:float(np.mean([float(r[k]) for r in subset if k not in ("delay","tail","stopped")
                         or r["trace"] in complete])) if complete or k not in ("delay","tail","stopped") else None
                       for k in metrics if k not in ("queue","stopped")},
                    queue=float(np.mean([float(r["queue"]) for r in subset])) if origin=="network" else None,
                    stopped=float(np.mean([float(r["stopped"]) for r in subset if r["trace"] in complete]))
                    if origin=="network" and complete else None))
            for k in metrics:
                ids = complete if k in ("delay","tail","stopped") else traces
                if not ids:
                    continue
                def matrix(arm,ids=ids):
                    return np.array([[float(table[arm,str(s) if arm in ARMS else "0",t][k])
                                      for t in ids] for s in SEEDS])
                x = matrix("B")
                for ref in ("new","hybrid",*BASE):
                    y = matrix(ref)
                    if k in ("delay","tail","stopped"):
                        both = common([r for r in net if r["arm"] in ("B",ref)])
                        u,v = matrix("B",both),matrix(ref,both)
                        matched.append(dict(regime=panel,origin=origin,metric=k,ref=ref,traces=len(both),
                            level=float(u.mean()),reference=float(v.mean()),**stats(u-v)))
                    meta = dict(regime=panel,origin=origin,metric=k,ref=ref,traces=len(ids))
                    paired.append(dict(**meta,level=float(x.mean()),reference=float(y.mean()),**stats(x-y)))
                    for s,u,v in zip(SEEDS,x,y):
                        seeds.append(dict(**meta,seed=s,level=float(u.mean()),reference=float(v.mean()),
                                          diff=float((u-v).mean())))
    export(dest/"matched.csv",matched)
    export(dest/"summary.csv",summary)
    export(dest/"paired.csv",paired)
    export(dest/"seeds.csv",seeds)
    save(dest/"report.json",dict(code=digest(Path(__file__)),source=digest(src/"audit.json")))


if __name__=="__main__":
    main(Path(sys.argv[1]))
