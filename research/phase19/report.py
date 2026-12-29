"""Cross seeds with stratified traffic clusters. Never pool duplicate models."""
from pathlib import Path
import sys
import tempfile
from statistics import mean
import numpy as np

from research.baseline import digest
from research.ddqn import GAMMA
from research.evaluate import save
from research.phase9.report import read_rows,grouped
from research.phase13.replay import RUN,SEEDS
from research.phase18.core import resample
from research.reporting.phase5 import require,read,export


def enrich(r,h,s):
    r["same_time"] = int(h["seconds"]==s["seconds"])
    r["exact_ok"] = int((r["exact120"]>0)==(r["delay"]<0))
    r["exact_cost"] = abs(r["delay"])*(1-r["exact_ok"])
    r["vs_exact"] = r["backup_ok"]-r["exact_ok"]
    r["aligned_change"] = r["backup_aligned"]-r["prefix_aligned"]
    r["switch"] = int(r["backup"]>0)
    r["prefix_switch"] = int(r["prefix"]>0)
    r["tail_sign"] = int((r["boot"]>0)==(r["tail"]>0))
    r["horizon"] = (h["seconds"]+s["seconds"])/2
    r["match"] = (h["match"]+s["match"])/2
    for name in ("forecast","realized"):
        r[name] = (h[name]+s[name])/2
    r["mae"] = mean(abs(x["forecast"]-x["realized"]) for x in (h,s))
    r["zero_mae"] = mean(abs(x["realized"]) for x in (h,s))
    r["gap_gain"] = r["no_boot_error"]-r["gap_error"]
    # Arithmetic decomposition of the discounted difference, not a causal attribution.
    ds,dh = GAMMA**s["seconds"],GAMMA**h["seconds"]
    timing = (ds-dh)*(s["forecast"]+h["forecast"])/2
    value = (ds+dh)*(s["forecast"]-h["forecast"])/2
    require(abs(timing+value-r["boot"])<1e-6,"Discount decomposition")
    r["timing_abs"],r["value_abs"] = abs(timing),abs(value)


def intervals(g):
    ordered = [sorted([r for r in g if r["seed"]==s],key=lambda r:(r["trace"],r["t"],r["light"]))
               for s in SEEDS]
    ids = [[(r["trace"],r["t"],r["light"]) for r in rows] for rows in ordered]
    require(all(x==ids[0] for x in ids),"Unpaired")
    w = resample(ordered[0])
    sw = np.random.default_rng(1901).multinomial(5,[.2]*5,size=len(w))/5
    for field in ("gain","vs_exact","cost_delta","aligned_change","gap_gain"):
        m = np.array([[r[field] for r in rows] for rows in ordered])
        draws = np.einsum("ij,jk,ik->i",sw,m,w)
        lo,hi = np.percentile(draws,[2.5,97.5])
        yield dict(metric=field,estimate=m.mean(),low=lo,high=hi)


def main(src):
    dest = Path(tempfile.mkdtemp(dir=RUN,prefix="analysis19-"))
    print(dest)
    require(digest(src/"pairs.csv")==read(src/"audit.json")["pairs"],"Source")
    rows = read_rows(src/"pairs.csv")
    def key(r):
        return tuple(r[k] for k in ("arm","mode","trace","light","phase","seed"))
    b = {(key(x),x["action"]):x for x in read_rows(src/"branches.csv")}
    for r in rows:
        enrich(r,b[key(r),0],b[key(r),1])
    summary,ci = [],[]
    for label,group in grouped(rows,["arm","mode"]):
        for name in ("all","seed","regime","both_match","same_time","light","phase"):
            for z,g in grouped(group,[] if name=="all" else [name]):
                info = dict(**label,group=name,level=z.get(name,"all"))
                summary.append(dict(**info,n=len(g),traces=len({x["trace"] for x in g}),
                    **{k:sum(x[k] for x in g) for k in ("fixed","spoiled","amplified")},
                    **{k:mean(x[k] for x in g) for k in (
                        "exact_ok","prefix_ok","backup_ok","actual_ok","behavior_ok","q_ok",
                        "prefix_aligned","backup_aligned","exact_cost","prefix_cost","backup_cost",
                        "actual_cost","gap_error","no_boot_error","tail_sign","forecast","realized",
                        "mae","zero_mae","match","horizon","timing_abs","value_abs","switch","prefix_switch")}))
                if name in ("all","regime"):
                    ci.extend(dict(**info,**x) for x in intervals(g))
    export(dest/"summary.csv",summary)
    export(dest/"intervals.csv",ci)
    export(dest/"diagnostics.csv",rows)
    save(dest/"audit.json",dict(code=digest(Path(__file__)),source=digest(src/"audit.json")))


if __name__=="__main__":
    main(Path(sys.argv[1]))
