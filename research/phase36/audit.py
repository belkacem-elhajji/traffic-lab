"""Audit pre-action state, realized timing, service and paired delay."""
import sys
import time
import tempfile
from pathlib import Path
import xml.etree.ElementTree as ET
from hashlib import sha256
from statistics import mean
from research.phase36 import collect
from research.phase36.collect import ROOT,read,save,digest,require,load,DURATIONS,OLD
from research.phase31.audit import paired,export,burden,classify,trips


def verify_action(rows,t,j,d):
    i = 2*t+int(j=="J2")
    for k in range(d+1):
        x = rows[i+2*k]
        expected = "hold" if k<d else ("forced_switch" if d==30 else "switch")
        require(x["light"]==j and int(x["t"])==t+k and int(x["age_before"])==30+k
                and x["applied"]==expected,"Duration")
    require(all(int(rows[i+2*k]["actual"])%2==1 for k in range(d,d+3))
            and int(rows[i+2*(d+3)]["actual"])%2==0,"Clearance")


def reference(obj):
    t = obj["trace"]
    if obj["duration"]==30:
        return ROOT/obj["reference"]
    if obj["duration"]!=0:
        return None
    if t<1900:
        src = ROOT/"runs/phase31-cgjepsnj"
        return src/read(src/f"{t}-original.json")["folder"]
    if t==1948:
        src = ROOT/"runs/phase35-smi71s24"
        return src/"cutoff"/read(src/"verified.json")["folder"]
    if t in (1905,1915,1925,1926,1929,1943):
        return OLD/"cutoff"/read(OLD/"cutoff"/f"{t}-traffic.json")["folder"]
    return None


def inspect(src,obj,base):
    path = src/obj["folder"]
    require(all(digest(path/k)==v for k,v in obj["hashes"].items()),"Hash")
    snap = sha256(ET.tostring(ET.parse(path/"before.xml").getroot())).hexdigest()
    require(snap==obj["snapshot"]==base["snapshot"] and obj["state"]==base["state"],"Start")
    t,j,d = obj["t"],obj["light"],obj["duration"]
    signals = load(path/"signals.csv")
    verify_action(signals,t,j,d)
    ref = reference(obj)
    data = trips(path)
    if ref:
        require(all(digest(ref/f)==digest(path/f) for f in ("signals.csv","queues.csv"))
                and trips(ref)==data,"Historical endpoint")
    m = read(path/"manifest.json")
    row = {k:obj[k] for k in ("trace","focus","light","t","duration","snapshot")}
    row.update(reproduced=bool(ref),failed=int(bool(m["unfinished"])),pending=m["scheduled"]-m["departed"],
               burden=burden(path,m),J1=None,J2=None)
    for k in ("scheduled","arrived_at_horizon","arrived","end_s","unfinished","mean_delay_s","p95_delay_s",
              "worst_origin_mean_s","mean_stopped_s","collision_samples","teleports"):
        row[k] = m.get(k)
    due = {v.get("id"):float(v.get("depart")) for v in ET.parse(path/obj["route"]).findall("vehicle")}
    entered = {x["id"]:float(x["depart"]) for x in data if float(x["depart"])>=0}
    require(len(entered)==m["departed"],"Entry count")
    row["entry_wait"] = mean(entered.get(i,6000)-s for i,s in due.items())
    if row["failed"]:
        last = max(float(x["arrival"]) for x in data)
        for k in ("J1","J2"):
            _,row[k] = classify(load(path/k/"monitor.csv"),m["unfinished"],last)
    row["gridlock"] = int(bool(row["J1"] or row["J2"]))
    return row


def summarize(groups):
    for scope in ("all","controls","common"):
        panel = [g for g in groups if scope=="all" or (scope=="controls" and not g[0]["focus"])
                 or (scope=="common" and not any(r["failed"] for r in g))]
        if not panel:
            continue
        for index,d in enumerate(DURATIONS):
            pairs = [(g[0],g[index]) for g in panel]
            result = dict(scope=scope,duration=d,n=len(panel),cleared=sum(not b["failed"] for a,b in pairs),
                rescued=sum(a["failed"] and not b["failed"] for a,b in pairs),
                harmed=sum(not a["failed"] and b["failed"] for a,b in pairs),
                gridlocks=sum(b["gridlock"] for a,b in pairs),unfinished=sum(b["unfinished"] for a,b in pairs))
            for k in ("mean_delay_s","p95_delay_s","worst_origin_mean_s","entry_wait","burden","mean_stopped_s"):
                v = [b[k]-a[k] for a,b in pairs if a[k] is not None and b[k] is not None]
                result[k+"_n"] = len(v)
                result[k],result[k+"_low"],result[k+"_high"] = paired(v)
                result[k+"_worse"] = sum(x>0 for x in v)
            yield result


def main(src):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="audit36-"))
    print(dest,flush=True)
    plan = read(src/"design.json")
    require(plan["code"]==digest(Path(collect.__file__)) and plan["cases"]==collect.design(),"Design")
    start = time.monotonic()
    objs,groups = [],[]
    for c in plan["cases"]:
        group = []
        for d in DURATIONS:
            f = src/f'{c["trace"]}-{d}.json'
            while not f.exists() or time.time()-f.stat().st_mtime<1:
                require(time.monotonic()-start<1200,"Incomplete")
                time.sleep(2)
            obj = read(f)
            require(obj["duration"]==d and all(obj[k]==v for k,v in c.items()),"Assignment")
            if d==0:
                base = obj
            group.append(inspect(src,obj,base))
            objs.append(obj)
        export(dest/f'{c["trace"]}.csv',group)
        groups.append(group)
    done = read(src/"complete.json")
    require(all(digest(src/f)==h for f,h in done["hashes"].items()) and
        sorted(objs,key=lambda x:(x["trace"],x["duration"]))==read(src/"results.json"),"Integrity")
    rows = [x for g in groups for x in g]
    export(dest/"runs.csv",rows)
    export(dest/"summary.csv",list(summarize(groups)))
    save(dest/"audit.json",dict(source=done,code=digest(Path(__file__)),runs=len(rows),
        starts=len({x["snapshot"] for x in rows}),reproduced=sum(x["reproduced"] for x in rows),
        collisions=sum(x["collision_samples"] for x in rows),teleports=sum(x["teleports"] for x in rows)))


if __name__=="__main__":
    main(Path(sys.argv[1]))
