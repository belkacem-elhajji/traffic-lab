"""Clustered comparison of realized returns on the paired training panel."""
from pathlib import Path
import tempfile
import time
import sys
import numpy as np

from research.baseline import digest
from research.evaluate import save
from research.phase9.report import read_rows
from research.phase12.audit import outcome, discounted
from research.phase13.replay import RUN, SEEDS
from research.phase16.core import features, controls, coverage, bins
from research.phase18.core import scores, streams, assess, resample
from research.reporting.phase5 import require, read, export

REF = "queue_0.995_full"
BANK = RUN/"analysis16-csi6nagc"/"training.csv"


def summarize(rows, methods):
    for col in ("all","regime","light","phase","pressure_group","material"):
        for value in (["all"] if col=="all" else sorted({r[col] for r in rows})):
            g = [r for r in rows if (col=="all" or r[col]==value) and abs(r["delay"])>=1e-8]
            if not g:
                continue
            w = resample(g)
            def stats(k):
                return np.array([assess(r["delay"],r[k]) for r in g])
            ref = stats(REF)
            for k in methods:
                x = stats(k)
                r = dict(group=col,level=value,method=k,n=len(g),traces=len({a["trace"] for a in g}),
                         ties=sum(abs(a[k])<1e-8 for a in g),correct=x[:,0].sum())
                for name,v in zip(("agreement","regret","agreement_gain","regret_delta"),
                                  (*x.T,*(x-ref).T)):
                    r[name] = v.mean()
                    r[name+"_lo"],r[name+"_hi"] = np.percentile(w@v,[2.5,97.5])
                yield r


def support(rows):
    bank = read_rows(BANK)
    for seed in SEEDS:
        for j in ("J1","J2"):
            for phase in (0,2):
                g = [x for x in bank if (x["seed"],x["light"],x["phase"],x["age"])==(seed,j,phase,30)]
                m = np.array([list(map(int,x["state"].split())) for x in g])
                acts = np.array([x["action"] for x in g])
                for r in rows:
                    if (r["light"],r["phase"])!=(j,phase):
                        continue
                    for radius in (0,4,12):
                        yield dict(trace=r["trace"],light=j,phase=phase,seed=seed,radius=radius,
                                   **coverage(m,acts,r["state"],radius))


def main(src):
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=RUN,prefix="analysis18-"))
    print(dest,flush=True)
    done = read(src/"complete.json")
    for k in ("design","results"):
        require(digest(src/(k+".json"))==done[k],"Input")
    cases = {c["trace"]:c for c in read(src/"design.json")["cases"]}
    runs, rows, anchors, totals = {}, [], [], []
    for block in read(src/"results.json"):
        c = cases[block["trace"]]
        data = {}
        def get(name):
            if name not in runs:
                p = src/name
                r = read(p/"manifest.json")
                require(r["seed"]==c["seed"],"Seed")
                runs[name] = dict(folder=name,trace=c["trace"],regime=c["regime"],**outcome(p,r,c))
                if not r["unfinished"]:
                    data[name] = streams(p,c["route"])
            return runs[name]
        get(block["base"])
        for a in block["pairs"]:
            anchors.append(a)
            info = {k:v for k,v in a.items() if k!="state"}
            info.update(pressure_group=bins(a["gap"]),features=" ".join(map(str,features(a["state"]))))
            paths = [a["hold"],a["switch"]]
            h,s = map(get,paths)
            if h["unfinished"] or s["unfinished"]:
                continue
            values = []
            for name in paths:
                x = scores(data[name],a["t"])
                steps = read(src/name/(a["light"]+"-intervals.json"))[a["idx"]:]
                n,reward = discounted(steps)
                require(abs(x[REF]-reward)<1e-6 and n==len(data[name]["queue"])-a["t"],"Reward mismatch")
                values.append(x)
                totals.append(dict(trace=a["trace"],light=a["light"],phase=a["phase"],folder=name,**x))
            delta = s["mean_delay_s"]-h["mean_delay_s"]
            p,act = controls(a["light"],a["state"])
            require(p==a["pressure"],"Pressure")
            methods = dict(max_pressure=2*p-1,actuated=2*act-1,fixed30=1,fixed42=-1,
                           **{k:values[1][k]-v for k,v in values[0].items()})
            rows.append(dict(**info,delay=delta,material=int(abs(delta)>=1),**methods))
    require(len(runs)==len(cases)+len(anchors),"Coverage")
    export(dest/"runs.csv",list(runs.values()))
    export(dest/"anchors.csv",anchors)
    export(dest/"support.csv",list(support(anchors)))
    if rows:
        export(dest/"returns.csv",totals)
        export(dest/"pairs.csv",rows)
        export(dest/"summary.csv",list(summarize(rows,methods)))
    save(dest/"audit.json",dict(seconds=time.monotonic()-start,source=done,bank=digest(BANK),
         code=digest(Path(__file__)),core=digest(Path(__file__).with_name("core.py")),
         anchors=len(anchors),complete=len(rows),runs=len(runs),failed=sum(bool(r["unfinished"]) for r in runs.values())))


if __name__=="__main__":
    main(Path(sys.argv[1]))
