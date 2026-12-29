"""How much independent time coverage and greedy agreement does replay supply?"""
from pathlib import Path
import tempfile
import sys
import numpy as np
import torch
from research.phase22.audit import inputs,checkpoint,model,SOURCE,models,margins,configure
from research.baseline import digest
from research.evaluate import save
from research.phase9.report import read_rows,grouped
from research.phase22.audit import RUN
from research.reporting.phase5 import require,read,export


def disjoint(bounds):
    count,end = 0,0
    for a,b in sorted(bounds,key=lambda p:p[1]):
        if a>=end:
            end = b
            count += 1
    return count


def first(times,mask):
    bad = np.asarray(times)[mask]
    ix = np.searchsorted(bad,times,side="right")
    return np.r_[bad,np.inf][ix]-times


@torch.inference_mode()
def main(src):
    configure()
    checks,records = inputs()
    bank = models()
    delays = []
    histories = {(r["seed"],r["episode"]):r for r in read_rows(src/"histories.csv")}
    dest = Path(tempfile.mkdtemp(dir=RUN,prefix="overlap22-"))
    print(dest)
    require(digest(src/"starts.csv")==read(src/"audit.json")["starts"],"Inputs")
    rows = read_rows(src/"starts.csv")
    results = []
    initial = {}
    for label,g in grouped(rows,["seed","episode","regime"]):
        s,ep = int(label["seed"]),int(label["episode"])
        if s not in initial:
            data = checkpoint(8,250,s,15,checks)
            initial[s] = {j:model(data[j]) for j in ("J1","J2")}
        h = histories[s,ep]
        path = SOURCE/h["folder"] if ep<=15 else records[8,250,s,16][1]
        require(digest(path/"manifest.json")==h["manifest"],"Manifest")
        full = [x for x in g if not x["long_short"]]
        own = {j:[r for r in g if r["light"]==j] for j in ("J1","J2")}
        spans = [(x["start"],x["start"]+x["long_seconds"]) for x in full]
        info = dict(**label,full=len(full),disjoint=disjoint(spans))
        for j,seq in own.items():
            info[j] = disjoint([(x["start"],x["start"]+x["long_seconds"]) for x in seq
                                if not x["long_short"]])
            raw = read(path/(j+"-intervals.json"))
            times = np.array([x["start"] for x in seq])
            actions = np.array([x["action"] for x in raw])
            for name,a in (("initial",initial[s][j]),("uniform",bank["15A",s,j]),("balanced",bank["17balanced",s,j])):
                different = (margins(a,[x["state"] for x in raw])>0).numpy()!=actions
                for x,n in zip(seq,first(times,different),strict=True):
                    require((n<x["long_seconds"])==(x["long_own_"+name]>0),"Mismatch position")
                    if not x["long_short"]:
                        delays.append(dict(**label,light=j,policy=name,index=x["index"],seconds=n))
        results.append(info)
    export(dest/"mismatch.csv",delays)
    export(dest/"overlap.csv",results)
    save(dest/"audit.json",dict(code=digest(Path(__file__)),source=digest(src/"audit.json")))


if __name__=="__main__":
    main(Path(sys.argv[1]))
