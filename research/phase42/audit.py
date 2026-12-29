"""Audit raw SUMO folders independently of the collector's final index."""
from pathlib import Path
from statistics import mean
from hashlib import sha256
import sys
import tempfile
import time
import torch
from research.phase42 import pilot as p
from research.phase42.pilot import (ROOT,OLD,read,save,digest,require,weights,SEEDS,PRIOR,FRESH,
    LEARNED,COMMIT,RULES,ARMS,a,verify,load,trips,timeout_only)
from research.phase40.audit import interval,export,burden
from research.signals import validate_network
from research.baseline import INPUT,NET

METRICS = ("mean_delay_s","p95_delay_s","worst_origin_mean_s","mean_stopped_s","E0_delay",
           "burden","entry_wait","E0_entry","completion","p95_network_queue","unfinished","failed",
           "J1_main","J1_cross","J2_main","J2_cross","J1_share","J2_share")


def pressure(q,groups,j,h):
    def score(phase):
        return sum(3*int(q[k])-sum(int(q.get(d,0)) for d in ds) for k,ds in groups[j,phase].items())
    return score(h)-score(2-h)


def source_matches(plan):
    raw = Path(p.__file__).read_bytes()
    # Original collector checked the training count on a new inference object after SUMO.
    return plan["code"] in {sha256(raw).hexdigest(),
        sha256(raw.replace(b'v["updates"]==0',b'v["updates"]==1920')).hexdigest()}


def inspect(path,m,c,k,s,groups,refs):
    t = c["trace"]
    name = k+str(s) if s else k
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
                    cap = 60 if k=="pressure" else 45
                    if k=="step5" and age%5:
                        require(not actual,"Cadence")
                    elif age>=cap or pressure(q[i-1],groups,j,h)!=0:
                        require(actual==(age>=cap or pressure(q[i-1],groups,j,h)<0),"Pressure")
    files = ["manifest.json","signals.csv","queues.csv","trips.xml"]
    decisions = []
    if k in LEARNED+COMMIT:
        files.append("decisions.json")
        events = read(path/"decisions.json")
        v = m["adapter"]
        agent = p.bank[s or 11]
        require(v["weights"]==weights(agent) and v["updates"]==v["epsilon"]==v["random"]==0,"Frozen")
        verify(sig,events,m["end_s"])
        with torch.no_grad():
            predictions = agent.online(torch.tensor([e["state"] for e in events])).argmax(1).tolist()
        for e,pred in zip(events,predictions,strict=True):
            i,j,h = e["t"],e["light"],e["phase"]
            gap = pressure(q[i-1],groups,j,h)
            require(abs(gap-120*e["state"][16])<1e-5 and pred==e["model_index"],"Observation")
            d = 0 if gap<0 else 15 if k=="binary" or gap>15 else 10 if gap>7 else 5
            chosen = a.ACTIONS[e["index"]]
            require(chosen==(d if k in COMMIT or k=="replace"+j else a.ACTIONS[pred]),"Choice")
            if k=="B":
                decisions.append(dict(trace=t,seed=s,light=j,t=i,phase=h,gap_thirds=gap,B=chosen,graded=d,
                    disagree=int(chosen!=d),before_horizon=int(i<1500)))
    row["reproduced"] = int(t in PRIOR and k in ("B","pressure","fixed30","scripted","actuated"))
    if row["reproduced"]:
        folder = OLD/("B" if s else "A")
        old = read(folder/f"{s or k}-done.json")
        ref = next(x for x in old["rows"] if x["trace"]==t and x["split"]=="validation")
        require(all(digest(path/f)==ref["hashes"][f] for f in ("queues.csv","signals.csv"))
                and trips(folder/ref["folder"])==data,"Historical")
    return row,decisions,{f:digest(path/f) for f in files}


def summarize(rows):
    by = {(r["arm"],r["seed"],r["trace"]):r for r in rows}
    for panel,ids in (("old",PRIOR),("fresh",FRESH)):
        common = [t for t in ids if not any(r["failed"] for r in rows if r["trace"]==t)]
        for k in LEARNED+COMMIT+RULES:
            sub = [r for r in rows if r["panel"]==panel and r["arm"]==k]
            out = dict(panel=panel,arm=k,n=len(sub),common=len(common),failures=sum(r["failed"] for r in sub))
            for metric in METRICS:
                ts = common if metric in METRICS[:5] else ids
                out[metric] = mean(r[metric] for r in sub if r["trace"] in ts) if ts else None
            yield "summary",out
        for left,right in ([("B",k) for k in LEARNED[1:]+COMMIT+RULES]+
                [("graded","step5"),("step5","cap45"),("cap45","pressure"),("graded","binary")]):
            def value(k,s,t):
                return by[k,s if k in LEARNED else 0,t][metric]
            for metric in METRICS:
                ts = common if metric in METRICS[:5] else ids
                if ts:
                    matrix = [[value(left,s,t)-value(right,s,t) for t in ts]
                              for s in (SEEDS if left in LEARNED else (0,))]
                    diff,lo,hi = interval(matrix,draws=3000)
                    yield "paired",dict(panel=panel,left=left,right=right,metric=metric,n=len(ts),
                        diff=diff,lo=lo,hi=hi)


def main(src):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="audit42-"))
    print(dest,flush=True)
    plan = read(src/"plan.json")
    require(source_matches(plan) and plan["source"]==digest(OLD/"complete.json") and
        read(src/"gate.json")["status"]=="passed","Source")
    p.setup()
    groups = validate_network(INPUT/NET)
    cases = {c["trace"]:c for c in plan["cases"]}
    require(tuple(cases)==PRIOR+FRESH,"Panel")
    names = {k+str(s) if s else k:(k,s) for k,s in ARMS}
    seen,refs,hashes = set(),{},{}
    rows,decisions = [],[]
    start = time.monotonic()
    while len(rows)<len(names)*len(cases):
        require(time.monotonic()-start<1000,"Missing simulations")
        before = len(rows)
        for folder in src.iterdir():
            if not folder.is_dir() or folder.name in hashes or folder.name.startswith("native-"):
                continue
            f = folder/"manifest.json"
            if not f.exists() or time.time()-f.stat().st_mtime<1:
                continue
            m = read(f)
            if m["status"]=="started" or m["seed"]==42:
                continue
            t = m["seed"]-10000
            k,s = names[m["policy"]]
            require((t,k,s) not in seen,"Duplicate")
            r,d,h = inspect(folder,m,cases[t],k,s,groups,refs)
            hashes[folder.name] = h
            seen.add((t,k,s))
            rows.append(r)
            decisions.extend(d)
        if before==len(rows):
            time.sleep(2)
        else:
            print(len(rows),flush=True)
    require(seen=={(t,k,s) for t in cases for k,s in ARMS},"Coverage")
    export(dest/"runs.csv",sorted(rows,key=lambda x:(x["trace"],x["arm"],x["seed"])))
    export(dest/"choices.csv",sorted(decisions,key=lambda x:(x["trace"],x["seed"],x["t"],x["light"])))
    save(dest/"hashes.json",hashes)
    res = list(summarize(rows))
    for label in ("summary","paired"):
        export(dest/(label+".csv"),[v for k,v in res if k==label])
    save(dest/"audit.json",dict(code=digest(Path(__file__)),collector=digest(Path(p.__file__)),
        plan=digest(src/"plan.json"),evidence=digest(dest/"hashes.json"),runs=len(rows),
        historical=sum(r["reproduced"] for r in rows),failed=sum(r["failed"] for r in rows),
        summed_run_seconds=sum(r["wall_s"] for r in rows),collisions=sum(r["collision_samples"] for r in rows),
        teleports=sum(r["teleports"] for r in rows)))


if __name__=="__main__":
    main(Path(sys.argv[1]))
