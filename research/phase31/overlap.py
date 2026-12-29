"""Cross-check identical actions and separate diagnostic subsets."""
from pathlib import Path
import tempfile
import sys
from research.phase31.audit import ROOT,load,read,digest,require,export,paired,trips,TRACES


def main(src,audit):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="overlap31-"))
    print(dest)
    require(read(src/"complete.json")==read(audit/"audit.json")["source"],"Panel")
    paths = {(r["trace"],r["arm"]):src/r["folder"] for r in read(src/"results.json")}
    runs = {(int(r["trace"]),r["arm"]):r for r in load(audit/"runs.csv")}
    groups = {}
    detail = []
    for t in TRACES:
        w,p = [runs[t,k] for k in ("warning","traffic")]
        both = w["t"] and p["t"]
        same = (w["light"],w["t"])==(p["light"],p["t"])
        if same:
            a,b = [paths[t,k] for k in ("warning","traffic")]
            require(trips(a)==trips(b) and all(digest(a/f)==digest(b/f) for f in
                    ("signals.csv","queues.csv")),"Identical intervention mismatch")
        if both:
            key = "identical" if same else "different"
        else:
            key = "warning_only" if w["t"] else "traffic_only" if p["t"] else "neither"
        delta = float(w["burden"])-float(p["burden"])
        groups.setdefault(key,[]).append(delta)
        detail.append(dict(trace=t,group=key,warning_t=w["t"],warning_light=w["light"],
            traffic_t=p["t"],traffic_light=p["light"],burden_difference=delta))
    export(dest/"overlap.csv",detail)
    summary = []
    for key,vals in groups.items():
        avg,lo,hi = paired(vals)
        summary.append(dict(group=key,n=len(vals),difference=avg,low=lo,high=hi))
    export(dest/"subsets.csv",summary)


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
