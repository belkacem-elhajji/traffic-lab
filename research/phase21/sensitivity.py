"""Exploratory longer horizons and size of the omitted future contribution."""
from pathlib import Path
import tempfile
import sys
import time
import numpy as np
from research.baseline import digest
from research.evaluate import save
from research.phase9.report import read_rows
from research.phase18.censor import ledger
from research.phase21.core import choose,metric
from research.phase21.report import panel
from research.phase21.score import SIM,SRC,RUN,SECONDS,evaluate,windows
from research.reporting.phase5 import require,read,export


def extended(seq,elapsed):
    out = windows(seq,elapsed,True)
    times = np.cumsum([x["seconds"] for x in seq])
    for n in (1200,1800):
        out["fixed",n] = min(elapsed,n)
        out["legal",n] = int(times[np.searchsorted(times,min(n,elapsed))])
    return out


def main(src):
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=RUN,prefix="sensitivity21-"))
    print(dest,flush=True)
    require(digest(src/"scores.csv")==read(src/"complete.json")["scores"],"Original scoring")
    good,_ = panel()
    paths = {r[k] for r in good for k in ("hold","switch")}
    cases = {c["trace"]:c for c in read(SRC/"design.json")["cases"]}
    anchors = {y["folder"]:(x["anchor"],y["manifest"])
               for x in read(SIM/"results.json") for y in x["histories"]}
    config = lambda r:(r["cost"],r["gamma"],r["window"],r["seconds"])
    old = {(r["folder"],config(r)):r["value"] for r in read_rows(src/"scores.csv")}
    values = {}
    for name in sorted(paths):
        x,sha = anchors[name]
        path = SIM/name
        r = read(path/"manifest.json")
        require(digest(path/"manifest.json")==sha and not r["unfinished"],"History")
        raw = read(path/(x["light"]+"-intervals.json"))[x["idx"]:]
        ends = extended(raw,r["end_s"]-x["t"])
        per = ledger(path,cases[x["trace"]]["route"],r)
        for z in evaluate(per,x["t"],ends):
            k = config(z)
            if z["seconds"] in (*SECONDS,0):
                require(abs(z["value"]-old[name,k])<1e-6,"Mismatch")
            values.setdefault(k,{})[name] = (z["value"],z["elapsed"])
    rows = []
    delay = np.array([x["delay"] for x in good])
    for (cost,rate,w,n),m in values.items():
        if not n:
            continue
        total = values[cost,rate,"full",0]
        arms = [[x[k] for x in good] for k in ("hold","switch")]
        h,s = [np.array([m[f] for f in names]) for names in arms]
        a,b = [np.array([total[f] for f in names]) for names in arms]
        p = choose(s[:,0]-h[:,0])
        full = choose(b[:,0]-a[:,0])
        acc,loss = metric(delay,p)
        prefix_gap = s[:,0]-h[:,0]
        tail = b[:,0]-a[:,0]-prefix_gap
        rows.append(dict(cost=cost,gamma=rate,window=w,seconds=n,accuracy=acc.mean(),regret=loss.mean(),
            terminal=np.mean(np.r_[h[:,1]==a[:,1],s[:,1]==b[:,1]]),
            prefix_scale=-np.mean(np.r_[h[:,0],s[:,0]]),
            remaining_weight=np.mean(rate**np.r_[h[:,1],s[:,1]]),
            omitted_cost=np.mean(np.r_[h[:,0]-a[:,0],s[:,0]-b[:,0]]),
            omitted_gap_mae=np.mean(abs(tail)),median_margin=np.median(abs(prefix_gap)),
            reversal=np.mean(p!=full),unequal=np.mean(h[:,1]!=s[:,1])))
    export(dest/"horizons.csv",rows)
    save(dest/"audit.json",dict(code=digest(Path(__file__)),seconds=time.monotonic()-start,
        source=digest(src/"scores.csv"),distinct=len(paths),new_windows=[1200,1800]))


if __name__=="__main__":
    main(Path(sys.argv[1]))
