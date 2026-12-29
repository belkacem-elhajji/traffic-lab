"""Audit all assigned trajectories against original pre-decision measurements."""
from collections import Counter
from pathlib import Path
import tempfile
import sys
import time
import numpy as np
from research.phase31 import collect as study
from research.phase31.collect import ARMS,TRACES,ROOT,cal,core,digest,require,save
from research.phase25.audit import load,read,trips,export
from research.phase27.audit import classify,interval
from research.phase29.audit import burden,paired,FIELDS
from research.phase7.branches import prefix


def expected(log,arm,threshold):
    if arm=="original":
        return None
    require(arm in ARMS,"Arm")
    return next(((t,j) for t,j,score,alert in log if
                 (alert if arm=="warning" else score>=threshold)),None)


def verify_timing(base,path,m,trigger):
    if not trigger:
        require(all(digest(base/k)==digest(path/k) for k in ("signals.csv","queues.csv"))
                and trips(base)==trips(path),"Unchanged trajectory")
        return 0
    t,j = trigger
    for name,n in (("signals.csv",2*t),("queues.csv",t)):
        require(prefix(base/name,n)==prefix(path/name,n),"Prehistory")
    orig = load(base/"signals.csv")
    sig = load(path/"signals.csv")
    i = 2*t+int(j=="J2")
    require(orig[i]["applied"]=="switch" and orig[i]["legal"]=="hold|switch" and
            int(orig[i]["age_before"])==30 and int(orig[i]["previous"])==m["adapter"]["trigger"]["phase"],
            "Baseline switch")
    for d in range(31):
        r = sig[i+2*d]
        require(int(r["age_before"])==30+d and r["applied"]==("hold" if d<30 else "forced_switch"),
                "Extension length")
    return 30


def audit_trace(src,objects):
    require([x["arm"] for x in objects]==list(ARMS),"Arm order")
    base = src/objects[0]["folder"]
    original = read(base/"manifest.json")
    events = cal.scan(base)
    output = []
    for obj in objects:
        arm,t = obj["arm"],obj["trace"]
        path = src/obj["folder"]
        require(all(digest(path/k)==v for k,v in obj["hashes"].items()),"Evidence")
        m = read(path/"manifest.json")
        require(all(m[k]==original[k] for k in ("inputs","config","seed","sumo","arguments","scheduled","python"))
            and m["seed"]==t+10000 and digest(src/obj["route"])==obj["sha"]==m["inputs"][obj["route"]]
            and not m["adapter"]["training"] and m["adapter"]["arm"]==arm,"Assignment")
        for j in ("J1","J2"):
            a = m["adapter"][j]
            require(a["before"]==a["after"]==original["adapter"][j]["before"] and
                    a["epsilon_end"]==a["random_actions"]==0,"Frozen")
        trigger = expected(events,arm,obj["threshold"])
        info = m["adapter"]["trigger"]
        require(trigger==((info["t"],info["light"]) if info else None),"First eligible trigger")
        shift = verify_timing(base,path,m,trigger)
        row = dict(trace=t,arm=arm,scheduled=m["scheduled"],trigger=int(bool(trigger)),
            light=trigger[1] if trigger else None,t=trigger[0] if trigger else None,extra_s=shift,
            failed=int(bool(m["unfinished"])),pending=m["scheduled"]-m["departed"],
            completion_pct=100*m["arrived_at_horizon"]/m["scheduled"],
            collisions=m["collision_samples"],teleports=m["teleports"],
            J1_onset=None,J2_onset=None)
        if row["failed"]:
            last = max(float(v["arrival"]) for v in trips(path))
            for j in ("J1","J2"):
                _,row[j+"_onset"] = classify(load(path/j/"monitor.csv"),m["unfinished"],last)
        row["gridlock"] = int(any(row[j+"_onset"] for j in ("J1","J2")))
        for k in FIELDS:
            row[k] = m.get(k)
        row["burden"] = burden(path,m)
        output.append(row)
    return output


def contrasts(rows):
    for new,ref in (("warning","original"),("traffic","original"),("warning","traffic")):
        for scope in ("all","both_active","all_complete"):
            group = [r for r in rows if scope=="all" or
                (scope=="both_active" and r["warning"]["trigger"] and r["traffic"]["trigger"]) or
                (scope=="all_complete" and not any(x["failed"] for x in r.values()))]
            if not group:
                continue
            for field in ("trigger","failed","gridlock","completion_pct",*FIELDS):
                data = [(x[new][field],x[ref][field]) for x in group
                        if x[new][field] is not None and x[ref][field] is not None]
                if not data:
                    continue
                v = [a-b for a,b in data]
                mean,lo,hi = paired(v)
                yield dict(scope=scope,new=new,reference=ref,metric=field,n=len(data),
                    mean_new=np.mean([a for a,b in data]),mean_reference=np.mean([b for a,b in data]),
                    difference=mean,low=lo,high=hi,lower=sum(x<0 for x in v),higher=sum(x>0 for x in v))


def report(rows):
    for arm in ARMS:
        data = [x[arm] for x in rows]
        active = [r for r in data if r["trigger"]]
        lo,hi = interval(sum(r["failed"] for r in data),len(data))
        yield dict(arm=arm,n=len(data),interventions=len(active),J1=sum(x["light"]=="J1" for x in active),
            J2=sum(x["light"]=="J2" for x in active),extra_s=sum(x["extra_s"] for x in data),
            median_t=np.median([x["t"] for x in active]) if active else None,
            failed=sum(x["failed"] for x in data),failure_low=lo,failure_high=hi,
            gridlock=sum(x["gridlock"] for x in data),unfinished=sum(x["unfinished"] for x in data),
            collisions=sum(x["collisions"] for x in data),teleports=sum(x["teleports"] for x in data),
            burden=np.mean([x["burden"] for x in data]),horizon_pct=np.mean([x["completion_pct"] for x in data]))


def main(src):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="audit31-"))
    print(dest,flush=True)
    plan = read(src/"protocol.json")
    require(plan["code"]==digest(Path(study.__file__)) and plan["logic"]==digest(Path(cal.__file__))
        and plan["conflicts"]==digest(Path(core.__file__)) and plan["calibration"]==cal.calibrate(),"Protocol")
    design = read(src/"design.json")
    require([(r["trace"],r["arm"]) for r in design]==[(t,a) for t in TRACES for a in ARMS]
        and len({r["sha"] for r in design})==len(TRACES),"Coverage")
    objects,rows = [],[]
    start = time.monotonic()
    for i in range(0,len(design),3):
        group = []
        for c in design[i:i+3]:
            f = src/f'{c["trace"]}-{c["arm"]}.json'
            while not f.exists() or time.time()-f.stat().st_mtime<1:
                require(time.monotonic()-start<1800,"Incomplete")
                time.sleep(2)
            obj = read(f)
            require(all(obj[k]==v for k,v in c.items()) and obj["threshold"]==plan["calibration"]["threshold"],
                    "Changed arm")
            group.append(obj)
        objects.extend(group)
        audited = audit_trace(src,group)
        export(dest/f'{group[0]["trace"]}.csv',audited)
        rows.append({x["arm"]:x for x in audited})
    while not (src/"complete.json").exists():
        require(time.monotonic()-start<1800,"Missing results")
        time.sleep(1)
    done = read(src/"complete.json")
    require(all(digest(src/k)==h for k,h in done["hashes"].items()) and
        sorted(objects,key=lambda x:(x["trace"],x["arm"]))==read(src/"results.json"),"Integrity")
    stats = list(report(rows))
    export(dest/"summary.csv",stats)
    export(dest/"paired.csv",list(contrasts(rows)))
    export(dest/"runs.csv",[v for r in rows for v in r.values()])
    save(dest/"audit.json",dict(code=digest(Path(__file__)),source=done,
        frequency_matched=abs(stats[1]["interventions"]-stats[2]["interventions"])<=len(rows)*.1,
        overlap=Counter(str((x["warning"]["trigger"],x["traffic"]["trigger"])) for x in rows)))


if __name__=="__main__":
    main(Path(sys.argv[1]))
