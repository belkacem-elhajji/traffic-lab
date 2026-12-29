"""Freeze matching before simulating any Phase 30 interventions."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
import tempfile
import time
from research.phase30 import match
from research.phase29.collect import prior,run,ROOT,ARMS,timetable,require,save,digest,read,SRC
from research.reporting.phase5 import export


def close(a,b):
    return (a["stage"]==b["stage"] and a["other"]==b["other"] and
            all(abs(a[k]-b[k])<=d for k,d in (("age",5),("partner",10),("local",20),
                ("downstream",10),("total",30),("t",200))))


def plan():
    rows,cases = [],[]
    for old,a,pool in match.pairs():
        trace,j = old["trace"],old["light"]
        keep = 3 if trace in (1709,1739,1758) else 1
        chosen = []
        for b in pool:
            if all(abs(b["t"]-x["t"])>=30 for x in chosen):
                chosen.append(b)
            if len(chosen)==keep:
                break
        require(len(chosen)==keep,"Match availability")
        for i,b in enumerate(chosen,1):
            tag = f"match{i}"
            rows.append(dict(trace=trace,light=j,panel=tag,candidates=len(pool),
                distance=match.distance(a,b),close=close(a,b),
                **{"warning_"+k:v for k,v in a.items()},**b))
            ages = {j:b["age"],("J1" if j=="J2" else "J2"):b["partner"]}
            for arm in ARMS:
                ends = {k:b["t"]+v for k,v in timetable(ages,j,arm).items()}
                cases.append(dict(old,panel=tag,arm=arm,t=b["t"],ends=ends))
    require(len(rows)==48 and len(cases)==144,"Panel")
    return rows,cases


def main():
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase30-"))
    print(dest,flush=True)
    rows,cases = plan()
    export(dest/"matches.csv",rows)
    save(dest/"design.json",dict(cases=cases,base="ae35ad5",code=digest(Path(__file__)),
        matcher=digest(Path(match.__file__)),matches=digest(dest/"matches.csv"),
        primary="nearest eligible moment on same original trajectory",
        sensitivity="two additional moments per previous failure and closer matches",
        seed="15A 11 update 750",workers=5))
    prior.check(dest)
    with ProcessPoolExecutor(5,initializer=prior.setup) as pool:
        jobs = [pool.submit(run,dest,c) for c in cases]
        results = []
        for f in as_completed(jobs):
            results.append(f.result())
            if len(results)%24==0:
                print(len(results),round(time.monotonic()-start,1),flush=True)
    save(dest/"results.json",sorted(results,key=lambda x:(x["trace"],x["panel"],x["arm"])))
    save(dest/"complete.json",dict(seconds=time.monotonic()-start,
        hashes={f:digest(dest/f) for f in ("design.json","results.json","matches.csv")}))


if __name__=="__main__":
    main()
