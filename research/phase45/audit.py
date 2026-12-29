"""Recompute all decisions and disaggregate delay and censored service by origin."""
from pathlib import Path
from statistics import mean
from research.evaluate import p95
from research.demand import REGIMES,ORIGINS
import sys
import tempfile
import time
import torch
from research.phase45 import pilot as p
from research.phase45.pilot import (ROOT,OLD,read,save,digest,require,weights,SEEDS,TRACES,
    LEARNED,RULES,ARMS,a,verify,load,timeout_only)
from research.phase40.audit import export,burden,trips
from research.signals import validate_network
from research.baseline import INPUT,NET

METRICS = ("mean_delay_s","p95_delay_s","worst_origin_mean_s","mean_stopped_s","E0_delay",
           "burden","entry_wait","E0_entry","completion","p95_network_queue","unfinished","failed",
           "J1_main","J1_cross","J2_main","J2_cross","J1_share","J2_share")


def pressure(q,groups,j,h):
    def score(phase):
        return sum(3*int(q[k])-sum(int(q.get(d,0)) for d in ds) for k,ds in groups[j,phase].items())
    return score(h)-score(2-h)


def inspect(path,m,c,k,s,groups,refs,executed):
    t = c["trace"]
    name = executed+str(s) if s else executed
    require(m["policy"]==name and m["seed"]==t+10000 and
        m["inputs"][c["route"]]==c["sha"] and all(digest(path/f)==h for f,h in m["inputs"].items())
        and (m["status"]=="ok" or timeout_only(m)) and not m["teleports"] and
        not m["collision_samples"],"Assignment")
    cfg = [m[h] for h in ("arguments","config","scheduled","inputs","sumo","seed")]
    require(refs.setdefault(t,cfg)==cfg,"Settings")
    q,sig,data = load(path/"queues.csv"),load(path/"signals.csv"),trips(path)
    require(len(sig)==2*len(q)==2*m["end_s"],"Clock")
    row = dict(panel=c["panel"],trace=t,arm=k,seed=s,folder=path.name,scheduled=m["scheduled"],
        failed=int(bool(m["unfinished"])),pending=m["scheduled"]-m["departed"],
        completion=100*m["arrived_at_horizon"]/m["scheduled"],burden=burden(path,m),
        E0_delay=m.get("origin_delay",{}).get("E0",{}).get("mean_s"))
    import xml.etree.ElementTree as ET
    due = {v.get("id"):(int(v.get("depart")),v.find("route").get("edges").split()[0])
           for v in ET.parse(path/c["route"]).findall("vehicle")}
    entered = {x["id"]:float(x["depart"]) for x in data if float(x["depart"])>=0}
    require(len(entered)==m["departed"],"Pending count")
    for key in ("entry_wait","E0_entry"):
        row[key] = mean(entered.get(i,6000)-u for i,(u,l) in due.items() if key=="entry_wait" or l=="E0")
    for key in (*METRICS[:4],"p95_network_queue","unfinished","arrived","wall_s","collision_samples","teleports"):
        row[key] = m.get(key)
    for z,j in enumerate(("J1","J2")):
        signals = sig[z::2]
        row[j+"_share"] = sum(x["actual"]=="2" for x in signals[:1500])/15
        for phase,label in (("2","main"),("0","cross")):
            lengths = [int(x["age_before"]) for x in signals if x["previous"]==phase
                       and x["applied"] in ("switch","forced_switch")]
            require(all(30<=n<=60 for n in lengths),"Green")
            row[j+"_"+label] = mean(lengths)
        if k in RULES:
            for i,x in enumerate(signals):
                age,h = int(x["age_before"]),int(x["previous"])
                if h%2 or age<30:
                    continue
                actual = x["applied"] in ("switch","forced_switch")
                if k in ("fixed30","scripted"):
                    require(actual==(age>=(30 if k=="fixed30" else 42)),"Fixed")
                elif k!="actuated":
                    if age>=60 or pressure(q[i-1],groups,j,h)!=0:
                        require(actual==(age>=60 or pressure(q[i-1],groups,j,h)<0),"Pressure")
    files = ["manifest.json","signals.csv","queues.csv","trips.xml"]
    changes = []
    if k in LEARNED:
        files.append("decisions.json")
        from research.phase45.offline import reconstruct
        at = reconstruct(path,c["route"])
        events = read(path/"decisions.json")
        v = m["adapter"]
        agent = p.prior.bank[s]
        require(v["weights"]==weights(agent) and v["updates"]==v["epsilon"]==v["random"]==0,"Frozen")
        verify(sig,events,m["end_s"])
        with torch.no_grad():
            predictions = agent.online(torch.tensor([e["state"] for e in events])).argmax(1).tolist()
        for e,pred in zip(events,predictions,strict=True):
            i,j,h = e["t"],e["light"],e["phase"]
            gap = pressure(q[i-1],groups,j,h)
            require(abs(gap-120*e["state"][16])<1e-5 and pred==e["model_index"],"Observation")
            chosen = a.ACTIONS[e["index"]]
            expected = a.ACTIONS[pred]
            if j=="J1" and h==0 and gap<0 and pred>0:
                d,w = at(i)
                require((d,w)==(e["recent"],e["waiting"]),"Demand counters")
                if i>=120 and (not changes or i-changes[-1]>=120):
                    recent = q[i-120:i]
                    clear = all(int(recent[-1][lane])==0 and mean(int(x[lane]) for x in recent)<=5
                                for lane in ("-E2_0","-E3_0"))
                    demand = d[0]>=18 and d[0]>=2*(d[1]+d[2])
                    pending = w[0]>=10
                    allow = {"B":False,"guard":mean(int(x["E0_0"]) for x in recent)>=12,
                             "demand":demand,"pending":pending,"combined":demand or pending}
                    if clear and allow[k] and (k=="guard" or not any(w[1:])):
                        expected = 0
            require(chosen==expected,"Override domain")
            if chosen!=a.ACTIONS[pred]:
                changes.append(i)
    row.update(changes=len(changes),before1500=sum(i<1500 for i in changes),
        first=changes[0] if changes else None)
    origins = []
    end = {x["id"]:x for x in data if float(x["arrival"])>=0}
    for l in ORIGINS:
        ids = [i for i in due if due[i][1]==l]
        missing = sum(i not in end for i in ids)
        times = [float(end[i]["timeLoss"])+float(end[i]["departDelay"]) for i in ids if i in end]
        waits = [entered.get(i,6000)-due[i][0] for i in ids]
        delays = [float(end[i]["arrival"])-due[i][0] if i in end else 6000-due[i][0] for i in ids]
        origins.append(dict(panel=c["panel"],trace=t,arm=k,seed=s,origin=l,n=len(ids),unfinished=missing,
            delay=mean(times) if not missing else None,tail=p95(times) if not missing else None,
            entry=mean(waits),entry95=p95(waits),burden=mean(delays),pending=sum(i not in entered for i in ids),
            completion=100*sum(i in end and float(end[i]["arrival"])<1500 for i in ids)/len(ids),
            stopped_area=sum(int(r[l+"_0"]) for r in q)/len(ids)))
    require(sum(o["unfinished"] for o in origins)==m["unfinished"] and
        round(sum(o["n"]*o["completion"] for o in origins)/100)==m["arrived_at_horizon"],"Origin accounting")
    if not m["unfinished"]:
        require(all(abs(o["delay"]-m["origin_delay"][o["origin"]]["mean_s"])<.0001 for o in origins),"Delay")
    return row,origins,{f:digest(path/f) for f in files}


def check_pair(src,b,x):
    # No divergence is possible until the first changed request.
    left,right = [src/o["folder"] for o in (b,x)]
    if not x["changes"]:
        require(all(digest(left/f)==digest(right/f) for f in ("signals.csv","queues.csv"))
                and trips(left)==trips(right),"No-op")
    else:
        from research.phase7.branches import prefix
        t = x["first"]
        for file,n in (("signals.csv",2*t),("queues.csv",t)):
            require(prefix(left/file,n)==prefix(right/file,n),"Prehistory")


def main(src):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="audit45-"))
    print(dest,flush=True)
    plan = read(src/"plan.json")
    require(plan["code"]==digest(Path(p.__file__)) and plan["parent"]==digest(Path(p.prior.__file__))
            and plan["source"]==digest(OLD/"complete.json") and read(src/"gate.json")["status"]=="passed","Source")
    p.setup()
    groups = validate_network(INPUT/NET)
    require(set(groups["J1",0])=={"-E2_0","-E3_0"},"Secondary approaches")
    require([c["trace"] for c in plan["cases"]]==list(TRACES),"Coverage")
    refs,rows,origins,objects = {},[],[],[]
    start = time.monotonic()
    def wait(file):
        while not file.exists() or time.time()-file.stat().st_mtime<1:
            require(time.monotonic()-start<1000,"Missing result")
            time.sleep(2)
    for c in plan["cases"]:
        base = {}
        for k,s in ARMS:
            name = k+str(s) if s else k
            file = src/f"{name}-{c['trace']}.json"
            wait(file)
            obj = read(file)
            require(all(obj[key]==v for key,v in c.items()) and (obj["arm"],obj["model"])==(k,s),"Assignment")
            path = src/obj["folder"]
            r,o,h = inspect(path,read(path/"manifest.json"),c,k,s,groups,refs,obj["executed"])
            require(h==obj["hashes"],"Raw hashes")
            if k=="B":
                base[s] = r
            if k in LEARNED and k!="B":
                check_pair(src,base[s],r)
            rows.append(r)
            origins.extend(o)
            objects.append(obj)
        export(dest/f'{c["trace"]}.csv',rows[-len(ARMS):])
        print(len(rows),flush=True)
    wait(src/"complete.json")
    done = read(src/"complete.json")
    require(all(digest(src/f)==h for f,h in done["hashes"].items()) and
        sorted(objects,key=lambda x:(x["trace"],x["arm"],x["model"]))==read(src/"results.json"),"Integrity")
    export(dest/"runs.csv",rows)
    export(dest/"origins.csv",origins)
    save(dest/"audit.json",dict(code=digest(Path(__file__)),source=digest(src/"complete.json"),
        seconds=done["seconds"],runs=len(rows),unique=len({r['folder'] for r in rows}),failed=sum(r["failed"] for r in rows),
        collisions=sum(r["collision_samples"] for r in rows),teleports=sum(r["teleports"] for r in rows),
        hashes={f:digest(dest/f) for f in ("runs.csv","origins.csv")}))


if __name__=="__main__":
    main(Path(sys.argv[1]))
