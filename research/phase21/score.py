"""Offline rescore of the Phase 20 branch evidence. No network values."""
from pathlib import Path
import tempfile
import time
import numpy as np

from research.baseline import digest
from research.evaluate import save
from research.phase9.report import read_rows
from research.phase13.replay import RUN
from research.phase18.censor import ledger
from research.phase19.audit import SRC
from research.reporting.phase5 import require,read,export

SIM = RUN/"phase20-w5zkyltc"
AUDIT = RUN/"audit20-fpz6o491"
SECONDS = (120,240,480,900)
RATES = (.995,.999,.9995,1.)
COSTS = ("queue","stopped","outstanding")


def windows(seq,elapsed,complete):
    ends = np.cumsum([x["seconds"] for x in seq])
    require(len(ends)>0 and min(np.diff(np.r_[0,ends]))>0,"Durations")
    require((seq[-1]["successor"] is None)==complete and
            all(x["successor"] is not None for x in seq[:-1]),"Terminal")
    require(ends[-1]==elapsed if complete else ends[-1]<elapsed,"Elapsed")
    out = {}
    for n in SECONDS:
        require(complete or ends[-1]>=n,"Censored before window")
        out["fixed",n] = min(n,elapsed)
        k = min(len(ends)-1,int(np.searchsorted(ends,n)))
        out["legal",n] = int(ends[k])
        require(0<=out["legal",n]-out["fixed",n]<=32,"Overshoot")
    if complete:
        out["full",0] = elapsed
    return out


def evaluate(series,t,ends):
    length = len(series["queue"])-t
    for rate in RATES:
        discounts = rate**np.arange(length)
        for cost in COSTS:
            values = np.cumsum(discounts*series[cost][t:])
            for (window,n),k in ends.items():
                yield dict(cost=cost,gamma=rate,window=window,seconds=n,elapsed=k,value=float(values[k-1]))


def main():
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=RUN,prefix="phase21-"))
    print(dest,flush=True)
    audit = read(AUDIT/"audit.json")
    require(audit["source"]==read(SIM/"complete.json") and
            all(digest(SIM/(k+".json"))==audit["source"][k] for k in ("results","design")) and
            all(digest(AUDIT/(k+".csv"))==audit[k] for k in ("branches","histories")),"Inputs")
    require(read(SIM/"design.json")["source"]["design"]==digest(SRC/"design.json"),"Routes")
    cases = {x["trace"]:x for x in read(SRC/"design.json")["cases"]}
    anchors = {y["folder"]:(x["anchor"],x["action"],y["manifest"])
               for x in read(SIM/"results.json") for y in x["histories"]}
    history = read_rows(AUDIT/"histories.csv")
    require(len(anchors)==len(history)==685,"Coverage")
    save(dest/"design.json",dict(source=digest(AUDIT/"audit.json"),code=digest(Path(__file__)),
        rates=RATES,windows=SECONDS,costs=COSTS,base="9268900",
        selection="minimum mean excess delay, separate fixed and legal, full is hindsight",
        panel="same complete pairs, equal weight per model-seed-anchor, omit duplicate 17uniform",
        folds="leave out one directional and one surge trace per replicate, all policies together"))
    totals = []
    check = {}
    for m in history:
        name = m["folder"]
        path = SIM/name
        x,act,sha = anchors[name]
        r = read(path/"manifest.json")
        c = cases[x["trace"]]
        require(c["split"]=="train" and digest(path/c["route"])==c["sha"] and
                digest(path/"manifest.json")==sha and r["adapter"]["snapshot"]==x["snapshot"] and
                r["unfinished"]==m["unfinished"] and m["action"]==act,"History")
        raw = read(path/(x["light"]+"-intervals.json"))[x["idx"]:]
        require(raw[0]["state"]==x["state"] and raw[0]["action"]==act,"Anchor")
        ends = windows(raw,r["end_s"]-x["t"],not r["unfinished"])
        per = ledger(path,c["route"],r)
        for row in evaluate(per,x["t"],ends):
            totals.append(dict(folder=name,**row))
            if row["cost"]=="queue" and row["gamma"]==.995:
                check[name,row["window"],row["seconds"]] = row["value"]
    branches = read_rows(AUDIT/"branches.csv")
    require(len(branches)==5600,"Assignments")
    for x in branches:
        f = x["folder"]
        n = 120 if x["mode"]==120 else 240
        require(abs(x["prefix"]-check[f,"legal",n])<1e-6,"Legal prefix")
        if not x["unfinished"]:
            require(abs(x["actual"]-check[f,"full",0])<1e-6 and
                    abs(x["exact120"]-check[f,"fixed",120])<1e-6,"Return")
    export(dest/"scores.csv",totals)
    save(dest/"complete.json",dict(seconds=time.monotonic()-start,scores=digest(dest/"scores.csv"),
                                   design=digest(dest/"design.json"),rows=len(totals)))
    print("Verified",len(totals))


if __name__=="__main__":
    main()
