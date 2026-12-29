"""Check matched prehistories, continuation sensitivity and calibration."""
from pathlib import Path
import tempfile
import sys
import numpy as np
from research.phase7.branches import prefix
from research.phase13.replay import RUN
from research.phase18.core import resample
from research.phase23.core import CONFIG
from research.phase23.loader import pairs as previous,verify as verify_previous
from research.phase24.loader import pairs,verify,fold
from research.reporting.phase5 import require,read,export


def match(a,b):
    require(a["policy"]=="reference" and b["policy"]=="alternative","Label order")
    for k in ("trace","regime","spec","anchor"):
        require(a[k]==b[k],"Mismatch "+k)
    require(len(a["history"])==len(b["history"])==(2 if a["anchor"] else 1),"Branch count")


def inspect(src,a,b):
    match(a,b)
    if a["anchor"] is None:
        return
    n = a["anchor"]["t"]+1
    for u,v in zip(a["history"],b["history"]):
        left,right = src/u["folder"],src/v["folder"]
        x,y = (read(p/"manifest.json") for p in (left,right))
        for k in ("scheduled","inputs","config","code","arguments","sumo","python","seed"):
            require(x[k]==y[k],"Unmatched "+k)
        for name,count in (("signals.csv",2*n),("queues.csv",n)):
            require(prefix(left/name,count)==prefix(right/name,count),"Different intervention")


def preference(x):
    h,s = x["branches"]
    return s["delay"]-h["delay"]


def calibration(rows,label):
    for light in ("all","J1","J2"):
        data = [x for x in rows if light in ("all",x["light"])]
        for k in CONFIG:
            y = [b["windows"][k] for x in data for b in x["branches"]]
            rms = np.sqrt(np.mean([w["reward"]**2 for w in y]))
            if light=="all" and k=="original":
                base = rms
            yield dict(panel=label,light=light,variant=k,n=len(y),rms=rms,
                       divisor=rms/base,terminal=sum(w["terminal"] for w in y))


def main(src,ref,alt,old):
    dest = Path(tempfile.mkdtemp(dir=RUN,prefix="comparison24-"))
    print(dest,flush=True)
    results = read(src/"results.json")
    by_key = {x["key"]:x for x in results}
    require(len(by_key)==len(results)==120,"Incomplete design")
    for root,label in ((ref,"reference"),(alt,"alternative")):
        m = read(root/"manifest.json")
        require(m["source"]==read(src/"complete.json") and m["policy"]==label,"Source")
        verify(root)
    verify_previous(old)
    require(read(old/"manifest.json")["weights"]==read(ref/"manifest.json")["weights"],"Weights")
    first,second,prior = list(pairs(ref)),list(pairs(alt)),list(previous(old))
    require(not {r["route_sha"] for r in prior}&{r["route_sha"] for r in first+second},"Trace reuse")
    paired = []
    other = {x["key"]:x for x in second}
    for item in results:
        if item["policy"]=="reference":
            inspect(src,item,by_key[item["key"].replace("reference","alternative")])
    for x in first:
        y = other.get(x["key"].replace("reference","alternative"))
        if y is None:
            continue
        require(x["snapshot"]==y["snapshot"] and x["state"]==y["state"],"Physical match")
        a,b = preference(x),preference(y)
        paired.append(dict(trace=x["trace"],light=x["light"],regime=x["regime"],fold=fold(x["trace"]),
            reference=a,alternative=b,flip=int(min(abs(a),abs(b))>=1e-8 and a*b<0),
            tied=int(min(abs(a),abs(b))<1e-8),shift=abs(b-a)))
    export(dest/"matched.csv",paired)
    summary = []
    for group in ("all","light","directional","surge","J1","J2"):
        g = [x for x in paired if group in ("all",x["regime"],x["light"])]
        weights = resample(g)
        row = dict(group=group,n=len(g),ties=sum(x["tied"] for x in g))
        for name in ("flip","shift"):
            v = np.array([x[name] for x in g])
            row[name] = v.mean()
            row[name+"_low"],row[name+"_high"] = np.percentile(weights@v,[2.5,97.5])
        summary.append(row)
    export(dest/"sensitivity.csv",summary)
    export(dest/"calibration.csv",[row for data,label in ((first,"reference"),(second,"alternative"),
         (prior+first,"expanded_reference")) for row in calibration(data,label)])


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
