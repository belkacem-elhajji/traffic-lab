"""Verify the prospective panel against pre-action queues on the zero arm."""
import sys
import time
import tempfile
from pathlib import Path
import xml.etree.ElementTree as ET
from hashlib import sha256
from statistics import mean
import numpy as np
from research.phase37 import collect
from research.phase37.collect import ROOT,save,digest,require,ARMS as DURATIONS,TRACES,regime
from research.phase31.audit import paired,export,burden,classify,trips,expected,cal,prefix,load,read
from research.phase36.audit import verify_action
from research.phase33.pilot import full_episode


def waits(due,entered,end=6000):
    require(entered.keys()<=due.keys(),"Unexpected entries")
    w = [entered.get(i,end)-s for i,s in due.items()]
    require(min(w)>=0,"Early entry")
    return dict(entry_wait=mean(w),entry_p95=float(np.percentile(w,95)),
                pending_seconds=sum(end-s for i,s in due.items() if i not in entered))


def inspect(src,obj,base,first):
    path = src/obj["folder"]
    ref = src/base["folder"]
    require(all(digest(path/k)==v for k,v in obj["hashes"].items()),"Hash")
    m,old = [read(p/"manifest.json") for p in (path,ref)]
    d = obj["arm"]
    require(all(m[k]==old[k] for k in ("inputs","config","seed","sumo","arguments","scheduled","python"))
            and m["seed"]==obj["trace"]+10000 and digest(src/obj["route"])==obj["sha"]==m["inputs"][obj["route"]]
            and not m["adapter"]["training"] and m["adapter"]["arm"]==d,"Assignment")
    info = m["adapter"]["trigger"]
    require(info==old["adapter"]["trigger"] and first==((info["t"],info["light"]) if info else None),"First eligible")
    data = trips(path)
    if first:
        t,j = first
        snap = sha256(ET.tostring(ET.parse(path/"before.xml").getroot())).hexdigest()
        require(snap==info["snapshot"],"Snapshot")
        for name,n in (("signals.csv",2*t),("queues.csv",t)):
            require(prefix(ref/name,n)==prefix(path/name,n),"Prehistory")
        verify_action(load(path/"signals.csv"),t,j,d)
    else:
        require(all(digest(path/k)==digest(ref/k) for k in ("signals.csv","queues.csv"))
                and trips(ref)==data,"Non-trigger")
    row = dict(trace=obj["trace"],regime=obj["regime"],duration=d,trigger=int(bool(info)),
        completion_pct=100*m["arrived_at_horizon"]/m["scheduled"])
    row.update({k:(info or {}).get(k) for k in ("light","t","phase","score","snapshot")})
    row.update(failed=int(bool(m["unfinished"])),pending=m["scheduled"]-m["departed"],
               burden=burden(path,m),J1=None,J2=None)
    for k in ("p95_network_queue","scheduled","arrived_at_horizon","arrived","end_s","unfinished","mean_delay_s","p95_delay_s",
              "worst_origin_mean_s","mean_stopped_s","collision_samples","teleports"):
        row[k] = m.get(k)
    due = {v.get("id"):float(v.get("depart")) for v in ET.parse(path/obj["route"]).findall("vehicle")}
    entered = {x["id"]:float(x["depart"]) for x in data if float(x["depart"])>=0}
    require(len(entered)==m["departed"],"Entry count")
    row.update(waits(due,entered))
    if row["failed"]:
        last = max(float(x["arrival"]) for x in data)
        for k in ("J1","J2"):
            _,row[k] = classify(load(path/k/"monitor.csv"),m["unfinished"],last)
    row["gridlock"] = int(bool(row["J1"] or row["J2"]))
    return row


def summarize(groups):
    scopes = dict(all=lambda x:True,triggered=lambda x:x["trigger"],surge=lambda x:x["regime"]=="surge",
        directional=lambda x:x["regime"]=="directional",light=lambda x:x["regime"]=="light",
        common=lambda x:True,common_triggered=lambda x:x["trigger"],common_surge=lambda x:x["regime"]=="surge")
    for scope,keep in scopes.items():
        panel = [g for g in groups if keep(g[0]) and
                 (not scope.startswith("common") or not any(r["failed"] for r in g))]
        if not panel:
            continue
        for index,d in enumerate(DURATIONS):
            pairs = [(g[0],g[index]) for g in panel]
            result = dict(scope=scope,duration=d,n=len(panel),cleared=sum(not b["failed"] for a,b in pairs),
                rescued=sum(a["failed"] and not b["failed"] for a,b in pairs),
                harmed=sum(not a["failed"] and b["failed"] for a,b in pairs),
                gridlocks=sum(b["gridlock"] for a,b in pairs),unfinished=sum(b["unfinished"] for a,b in pairs))
            for k in ("mean_delay_s","p95_delay_s","worst_origin_mean_s","entry_wait","burden","mean_stopped_s",
                      "p95_network_queue","completion_pct","entry_p95","failed","gridlock"):
                v = [b[k]-a[k] for a,b in pairs if a[k] is not None and b[k] is not None]
                result[k+"_level"] = mean(b[k] for a,b in pairs if a[k]!=None and b[k]!=None) if v else None
                result[k+"_n"] = len(v)
                result[k],result[k+"_low"],result[k+"_high"] = paired(v)
                result[k+"_worse"] = sum((x<0 if k=="completion_pct" else x>0) for x in v)
            yield result


def main(src):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="audit37-"))
    print(dest,flush=True)
    plan = read(src/"protocol.json")
    design = read(src/"design.json")
    require(plan["code"]==digest(Path(collect.__file__)) and plan["logic"]==digest(Path(cal.__file__))
        and len(design)==4*len(TRACES) and len({c["sha"] for c in design})==len(TRACES),"Plan")
    start = time.monotonic()
    objs,groups = [],[]
    for t in TRACES:
        group = []
        for d in DURATIONS:
            f = src/f"{t}-{d}.json"
            while not f.exists() or time.time()-f.stat().st_mtime<1:
                require(time.monotonic()-start<1800,"Incomplete")
                time.sleep(2)
            obj = read(f)
            c = design[len(objs)]
            require(obj["arm"]==d and obj["trace"]==t and obj["threshold"]==34 and obj["regime"]==regime(t)
                    and all(obj[k]==v for k,v in c.items()),"Assignment")
            if d==0:
                base = obj
                with full_episode():
                    first = expected(cal.scan(src/base["folder"]),"traffic",34)
            group.append(inspect(src,obj,base,first))
            objs.append(obj)
        export(dest/f"{t}.csv",group)
        groups.append(group)
    done = read(src/"complete.json")
    require(all(digest(src/f)==h for f,h in done["hashes"].items()) and
        sorted(objs,key=lambda x:(x["trace"],x["arm"]))==read(src/"results.json"),"Integrity")
    rows = [x for g in groups for x in g]
    export(dest/"runs.csv",rows)
    export(dest/"summary.csv",list(summarize(groups)))
    save(dest/"audit.json",dict(source=done,code=digest(Path(__file__)),runs=len(rows),
        starts=len({x["snapshot"] for x in rows if x["trigger"]}),scenarios=len(groups),
        collisions=sum(x["collision_samples"] for x in rows),teleports=sum(x["teleports"] for x in rows)))


if __name__=="__main__":
    main(Path(sys.argv[1]))
