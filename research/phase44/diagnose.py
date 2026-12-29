"""Replay 2702, then restore exactly one B choice before resuming the old rule."""
import tempfile
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor
from research.phase44.pilot import (ROOT,Trial,prior,setup,read,save,digest,require,verify,
    load,timeout_only,evaluate,LIMIT,a,weights)
from research.phase28.dev import Dual
from research.phase28.core import geometry,features
from research.phase27.audit import classify,trips,export
from research.phase7.branches import prefix
from research.phase29.audit import burden

SRC = ROOT/"runs/phase43-48q4idyx"


class Monitored(Dual,Trial):
    pass


def evidence(name):
    item = read(SRC/f"{name}71-2702.json")
    path = SRC/item["folder"]
    require(item in read(SRC/"results.json") and all(digest(path/f)==v for f,v in item["hashes"].items()),"Old data")
    return path


def run(job):
    dest,kind,skip = job
    ref = evidence("target" if kind!="B" else "B")
    old = read(ref/"manifest.json")
    route = ref/"surge-2702.rou.xml"
    trial = Monitored(kind+str(skip or ""),prior.bank[71],route,0)
    trial.kind,trial.skip = kind,skip
    m = evaluate(dest,route,12702,trial.policy_name,LIMIT,trial)
    require(m["status"]=="ok" or timeout_only(m),"Safety")
    path = dest/m["folder"]
    require(all(m[k]==old[k] for k in ("seed","config","inputs","arguments","sumo","scheduled"))
        and m["adapter"]["weights"]==old["adapter"]["weights"]==weights(prior.bank[71]),"Match")
    events = read(path/"decisions.json")
    verify(load(path/"signals.csv"),events,m["end_s"])
    if skip:
        for f,n in (("signals.csv",2*skip),("queues.csv",skip)):
            require(prefix(path/f,n)==prefix(ref/f,n),"Identical start")
        e = next(e for e in events if e["light"]=="J1" and e["t"]==skip)
        original = next(o for o in read(ref/"decisions.json") if o["light"]=="J1" and o["t"]==skip)
        require(e["state"]==original["state"] and e["index"]==original["model_index"]>0
                and original["index"]==0,"Restored")
    elif kind!="guard":
        require(all(digest(ref/f)==digest(path/f) for f in ("signals.csv","queues.csv"))
            and trips(ref)==trips(path),"Reproduction")
    elif all(e["index"]==e["model_index"] for e in events):
        b = evidence("B")
        require(all(digest(b/f)==digest(path/f) for f in ("signals.csv","queues.csv"))
            and trips(b)==trips(path),"Guard no-op")
    last = max(float(r["arrival"]) for r in trips(path))
    row = dict(kind=kind,restore=skip,extra=a.ACTIONS[original["model_index"]] if skip else None,
        folder=path.name,changes=sum(e["index"]!=e["model_index"] for e in events),
        unfinished=m["unfinished"],pending=m["scheduled"]-m["departed"],last_arrival=last,
        delay=m.get("mean_delay_s"),outstanding=burden(path,m))
    for j in ("J1","J2"):
        mon = load(path/j/"monitor.csv")
        status,onset = classify(mon,m["unfinished"],last)
        row[j+"_status"],row[j+"_full"] = status,onset
        row[j+"_last_exit"] = len(mon)-int(mon[-1]["gap"])
        row[j+"_pair"] = row[j+"_occupants"] = None
        if onset:
            dwell = {}
            for x in mon:
                dwell = {k:dwell.get(k,0)+1 for k in x["occupants"].split()}
            overlap = features(dwell,*geometry(path/"network2.net.xml",j))[0]
            row[j+"_pair"] = len(mon)-overlap+1 if overlap>=300 else None
            row[j+"_occupants"] = mon[-1]["occupants"]
    save(dest/(path.name+".json"),row)
    return row


def main():
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="diagnose44-"))
    print(dest,flush=True)
    require(digest(SRC/"results.json")==read(SRC/"complete.json")["hashes"]["results.json"],"Archive")
    times = [e["t"] for e in read(evidence("target")/"decisions.json") if e["index"]!=e["model_index"]]
    require(len(times)==24,"Coverage")
    jobs = [(dest,k,None) for k in ("target","B","guard")]+[(dest,"target",t) for t in times]
    with ProcessPoolExecutor(2,initializer=setup) as pool:
        rows = list(pool.map(run,jobs))
    export(dest/"diagnosis.csv",rows)
    save(dest/"diagnosis.json",dict(code=digest(Path(__file__)),source=digest(SRC/"results.json"),
        total=len(rows),hashes={r["folder"]:{f:digest(dest/r["folder"]/f) for f in
        ("manifest.json","signals.csv","queues.csv","trips.xml","decisions.json","J1/monitor.csv","J2/monitor.csv")}
        for r in rows}))


if __name__=="__main__":
    main()
