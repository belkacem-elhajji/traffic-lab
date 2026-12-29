"""Follow the same vehicles already waiting to enter at the intervention."""
import sys
import tempfile
from pathlib import Path
from statistics import mean
import xml.etree.ElementTree as ET
from research.phase37.audit import (ROOT,read,save,export,paired,require,TRACES,DURATIONS,
    trips,digest)


def pending(due,entry,t):
    # The decision at t precedes departures stamped t.
    return {i for i,s in due.items() if s<t<=entry.get(i,6000)}


def cohort(src,t):
    records = []
    for d in DURATIONS:
        obj = read(src/f"{t}-{d}.json")
        p = src/obj["folder"]
        m = read(p/"manifest.json")
        require(digest(p/"trips.xml")==obj["hashes"]["trips.xml"],"Trips")
        if d==0:
            due = {v.get("id"):int(v.get("depart")) for v in ET.parse(p/obj["route"]).findall("vehicle")}
        entry = {x["id"]:float(x["depart"]) for x in trips(p) if float(x["depart"])>=0}
        require(len(pending(due,entry,1500))==len(due)-m["departed_at_horizon"],"Horizon count")
        info = m["adapter"]["trigger"]
        clock = info["t"] if info else None
        ids = pending(due,entry,clock) if info else set()
        if d==0:
            base = ids
        require(ids==base,"Pending IDs")
        waits = [entry.get(i,6000)-clock for i in sorted(ids)]
        records.append(dict(trace=t,regime=obj["regime"],duration=d,t=clock,
            pending_1500=len(due)-m["departed_at_horizon"],pending_6000=len(due)-len(entry),
            pending_before=len(ids),remaining_wait=mean(waits) if ids else None,
            still_outside=len(ids-entry.keys()),failed=int(bool(m["unfinished"]))))
    return records


def main(src):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="pending37-"))
    print(dest,flush=True)
    objs = read(src/"results.json")
    require(digest(src/"results.json")==read(src/"complete.json")["hashes"]["results.json"] and
            objs==[read(src/f"{t}-{d}.json") for t in TRACES for d in DURATIONS],"Panel")
    groups = [cohort(src,t) for t in TRACES]
    export(dest/"pending.csv",[x for g in groups for x in g])
    timing = []
    for late in (False,True):
        subset = [g for g in groups if g[0]["t"] and (g[0]["t"]>2100)==late and
                  g[0]["pending_before"] and not any(x["failed"] for x in g)]
        if subset:
            for i,d in enumerate(DURATIONS):
                delta = [g[i]["remaining_wait"]-g[0]["remaining_wait"] for g in subset]
                change,lo,hi = paired(delta)
                timing.append(dict(after_2100=late,duration=d,n=len(delta),delta_s=change,low=lo,high=hi))
    if timing:
        export(dest/"timing.csv",timing)
    summary = []
    for common in (False,True):
        panel = [g for g in groups if g[0]["pending_before"] and
                 (not common or not any(x["failed"] for x in g))]
        if not panel:
            continue
        for i,d in enumerate(DURATIONS):
            changes = [g[i]["remaining_wait"]-g[0]["remaining_wait"] for g in panel]
            diff,lo,hi = paired(changes)
            summary.append(dict(common=common,duration=d,traces=len(panel),
                vehicles=sum(g[i]["pending_before"] for g in panel),
                outside_end=sum(g[i]["still_outside"] for g in panel),
                remaining_s=mean(g[i]["remaining_wait"] for g in panel),
                delta_s=diff,low=lo,high=hi,worse=sum(x>0 for x in changes)))
    if summary:
        export(dest/"cohort.csv",summary)
    save(dest/"check.json",dict(code=digest(Path(__file__)),source=digest(src/"results.json")))


if __name__=="__main__":
    main(Path(sys.argv[1]))
