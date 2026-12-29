"""Audit actual interventions and report trace-paired benefits and harms."""
from pathlib import Path
import tempfile
import time
import sys
import numpy as np
from research.phase29.collect import SRC,ROOT,ARMS,load,digest,require,read,save
from research.phase25.replay import trips
from research.reporting.phase5 import export

FIELDS = ("mean_delay_s","p95_delay_s","mean_stopped_s","worst_origin_mean_s",
          "p95_network_queue","arrived_at_horizon","end_s","unfinished","burden")


def burden(path,m):
    """Mean time outstanding from scheduled departure, censored at 6000 s."""
    import xml.etree.ElementTree as ET
    due = {x.get("id"):float(x.get("depart")) for x in
           ET.parse(path/next(k for k in m["inputs"] if k.endswith(".rou.xml"))).findall("vehicle")}
    done = {x["id"]:float(x["arrival"]) for x in trips(path) if float(x["arrival"])>=0}
    require(len(done)==m["arrived"]==len(due)-m["unfinished"] and done.keys()<=due.keys(),"Trips")
    return sum(done.get(i,6000)-t for i,t in due.items())/len(due)


def check(src,obj):
    base,path = SRC/obj["base"],src/obj["folder"]
    require(all(digest(path/f)==h for f,h in obj["hashes"].items()),"Hash")
    old,m = [read(p/"manifest.json") for p in (base,path)]
    t = obj["t"]
    actual,control = [load(p/"signals.csv") for p in (path,base)]
    require(actual[:2*t]==control[:2*t],"Unmatched signals")
    row = {k:obj[k] for k in ("panel","trace","arm","light","t")}
    row.update(failed_base=bool(old["unfinished"]),scheduled=m["scheduled"],
               collision_samples=m["collision_samples"],teleports=m["teleports"])
    for j in ("J1","J2"):
        i = int(j=="J2")
        def end(log):
            return next(int(x["t"]) for x in log[2*t+i::2] if x["applied"] in ("switch","forced_switch"))
        u,v = end(control),end(actual)
        if j in obj["ends"]:
            require(v==obj["ends"][j],"Missed switch")
        row["base_"+j] = u
        row["new_"+j] = v
    row["changed"] = any(a["actual"]!=b["actual"] for a,b in zip(actual,control))
    if not row["changed"]:
        require(len(actual)==len(control) and digest(base/"queues.csv")==digest(path/"queues.csv")
                and trips(base)==trips(path),"No-op drift")
    for p,r in ((base,old),(path,m)):
        r["burden"] = burden(p,r)
    for k in FIELDS:
        row["base_"+k],row[k] = old.get(k),m.get(k)
        row["delta_"+k] = m[k]-old[k] if k in m and k in old else None
    return row


def paired(values):
    if not values:
        return None,None,None
    x = np.array(values)
    rng = np.random.default_rng(2901)
    draws = rng.choice(x,(10000,len(x))).mean(axis=1)
    return float(x.mean()),*np.percentile(draws,[2.5,97.5])


def summary(rows):
    for arm in ARMS:
        group = [r for r in rows if r["panel"]=="first" and r["arm"]==arm]
        failed = [r for r in group if r["failed_base"]]
        good = [r for r in group if not r["failed_base"]]
        require(len(failed)==3 and len(good)==39,"Cohorts")
        for cohort,data in (("failed",failed),("recovered",good)):
            row = dict(arm=arm,cohort=cohort,n=len(data),changed=sum(r["changed"] for r in data),
                       cleared=sum(r["unfinished"]==0 for r in data),
                       unfinished=sum(r["unfinished"] for r in data),
                       worse_delay=sum((r["delta_mean_delay_s"] or 0)>0 for r in data))
            for k in FIELDS:
                vals = [r["delta_"+k] for r in data if r["delta_"+k] is not None]
                row[k],row[k+"_lo"],row[k+"_hi"] = paired(vals)
            yield row


def main(src):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="audit29-"))
    print(dest,flush=True)
    design = read(src/"design.json")
    require(design["code"]==digest(Path(__file__).with_name("collect.py")),"Collector")
    rows,objects = [],[]
    start = time.monotonic()
    for c in design["cases"]:
        f = src/f'{c["trace"]}-{c["panel"]}-{c["arm"]}.json'
        while not f.exists() or time.time()-f.stat().st_mtime<1:
            require(time.monotonic()-start<1200,"Incomplete")
            time.sleep(2)
        obj = read(f)
        require(all(obj[k]==v for k,v in c.items()),"Assignment")
        objects.append(obj)
        rows.append(check(src,obj))
    while not (src/"complete.json").exists():
        require(time.monotonic()-start<1200,"Completion")
        time.sleep(1)
    done = read(src/"complete.json")
    require(all(digest(src/f)==h for f,h in done["hashes"].items()) and
            sorted(objects,key=lambda x:(x["trace"],x["panel"],x["arm"]))==read(src/"results.json"),"Integrity")
    export(dest/"paired.csv",rows)
    export(dest/"summary.csv",list(summary(rows)))
    save(dest/"audit.json",dict(code=digest(Path(__file__)),source=done,runs=len(rows),
        teleports=sum(x["teleports"] for x in rows),collisions=sum(x["collision_samples"] for x in rows)))


if __name__=="__main__":
    main(Path(sys.argv[1]))
