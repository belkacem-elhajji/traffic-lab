"""Audit training and frozen paired validation from raw SUMO artifacts."""
from pathlib import Path
import tempfile
import sys
import time
from statistics import mean
import torch
from research.phase49 import pilot as p
from research.phase49.pilot import (ROOT,OLD,read,save,digest,require,weights,SEEDS,BASE,a,load)
from research.phase48.audit import score,trips,export,ORIGINS
from research.phase41.audit import validate_rewards
from research.phase45.offline import schedule
from research.phase42.pilot import seconds
from research.phase45.audit import pressure
from research.signals import validate_network
from research.baseline import INPUT,NET


def inspect(src,plan,kind,s,refs):
    name = kind+str(s) if s else kind
    obj = read(src/f"{name}-done.json")
    cases = [c for c in plan["cases"] if kind=="hybrid" or c["split"]=="validation"]
    groups = validate_network(INPUT/NET)
    logs,roads = [],[]
    if kind=="hybrid":
        models = {n:p.restore(src/f"seed{s}-{n}.pt",obj["snapshots"][str(n)],src/"plan.json",s,n)
                  for n in (0,10,20,30)}
        before = weights(models[0])
        require(before==weights(a.Agent(s))!=weights(models[30]),"Initialization")
        file = f"B/{s}-done.json"
        require(digest(OLD/file)==read(OLD/"complete.json")["hashes"][file],"B archive")
        ref = read(OLD/file)
        require(before==weights(p.reference(OLD/"B",s,0,ref["snapshots"])),"Matched B initialization")
        model = models[30]
    elif kind=="graded":
        model = a.graded()
        before = weights(model)
    else:
        file = f"B/{s}-done.json" if s else f"A/{kind}-done.json"
        require(digest(OLD/file)==read(OLD/"complete.json")["hashes"][file],"Reference")
        prior = read(OLD/file)
        archived = {r["trace"]:r for r in prior["rows"]}
        if s:
            model = p.reference(OLD/"B",s,30,prior["snapshots"])
            before = weights(model)
    for c,r in zip(cases,obj["rows"],strict=True):
        t,ep = c["trace"],c["episode"]
        train = c["split"]=="train"
        path = src/r["folder"]
        m = read(path/"manifest.json")
        require(all(r[k]==v for k,v in c.items()) and name==m["policy"]==r["policy"] and
                m["seed"]==t+10000 and m["inputs"][c["route"]]==c["sha"] and
                all(digest(path/f)==h for f,h in (r["hashes"]|m["inputs"]).items()),"Evidence")
        cfg = [m[k] for k in ("seed","config","scheduled","inputs","sumo","arguments")]
        require(refs.setdefault(t,cfg)==cfg and (m["status"]=="ok" or p.timeout_only(m)) and
                not m["teleports"] and not m["collision_samples"],"Safety or matching")
        data = trips(path)
        if kind not in ("hybrid","graded"):
            old = archived[t]
            require(all(old["hashes"][f]==r["hashes"][f] for f in ("queues.csv","signals.csv"))
                    and data==trips((OLD/file).parent/old["folder"]),"Reference replay")
        sig = load(path/"signals.csv")
        require(len(sig)==2*m["end_s"] and all(30<=int(x["age_before"])<=60 for x in sig
                if x["applied"] in ("switch","forced_switch")),"Green timing")
        common = dict(arm=kind,seed=s,trace=t,regime=c["regime"],split=c["split"])
        results = score(m,data,schedule(path/c["route"]))
        roads.extend(dict(**common,**o) for o in results[1:])
        row = dict(**common,**results[0],folder=r["folder"],seconds=m["wall_s"],queue=m["p95_network_queue"],
                   stopped=m.get("mean_stopped_s"),loss=r.get("loss"),updates=r.get("updates"),
                   copies=r.get("copies"),epsilon=r.get("epsilon"),random=r.get("explored"),
                   decisions=r.get("decisions"),before=r.get("before"),after=r.get("after"))
        if s or kind=="graded":
            events = read(path/"decisions.json")
            p.verify(sig,events,m["end_s"])
            v = m["adapter"]
            require(before==v["weights"]==r["before"] and v["epsilon"]==(p.epsilon(ep) if train else 0)
                    and v["random"]==r["explored"]==sum(e["random"] for e in events),"Continuity")
            if kind in ("hybrid","graded"):
                validate_rewards(path,events,m,c["route"],data,"B")
                q = load(path/"queues.csv")
                for e in events:
                    thirds = pressure(q[e["t"]-1],groups,e["light"],e["phase"])
                    require(abs(thirds-120*e["state"][16])<1e-5,"Pressure input")
                    if kind=="graded":
                        require(e["index"]*5==seconds(thirds/3),"Pressure baseline")
            if train:
                require(r["updates"]==64*ep and r["copies"]==64*ep//200 and
                        (ep not in models or weights(models[ep])==r["after"]),"Training")
            else:
                require(not v["random"] and r["after"]==before==weights(model),"Frozen")
                if kind=="hybrid":
                    require(r["updates"]==1920 and v["updates"]==1920,"Final model")
                with torch.no_grad():
                    pred = model.online(torch.tensor([e["state"] for e in events])).argmax(1)
                require(pred.tolist()==[e["index"] for e in events],"Greedy decisions")
            before = r["after"]
        logs.append(row)
    return logs,roads


def main(src):
    p.configure()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="audit49-"))
    print(dest,flush=True)
    plan = read(src/"plan.json")
    require(plan["mode"]=="campaign" and plan["cases"]==read(OLD/"plan.json")["cases"] and
            all(digest(ROOT/f)==h for f,h in plan["code"].items()) and
            read(src/"gate.json")["status"]=="passed","Plan")
    jobs = [(k,s) for k in ("hybrid","B") for s in SEEDS]+[(k,0) for k in BASE]
    require(plan["jobs"]==list(map(list,jobs)),"Panel")
    start = time.monotonic()
    def wait(f):
        while not f.exists() or time.time()-f.stat().st_mtime<1:
            require(time.monotonic()-start<1550,"Missing output")
            time.sleep(2)
    refs,logs,roads,hashes = {},[],[],{}
    for k,s in jobs:
        f = (k+str(s) if s else k)+"-done.json"
        wait(src/f)
        hashes[f] = digest(src/f)
        x,y = inspect(src,plan,k,s,refs)
        logs.extend(x)
        roads.extend(y)
        print(f,len(logs),flush=True)
    wait(src/"complete.json")
    done = read(src/"complete.json")
    require(all(digest(src/f)==h for f,h in done["hashes"].items()) and hashes.items()<=done["hashes"].items(),"Integrity")
    export(dest/"runs.csv",logs)
    export(dest/"origins.csv",roads)
    save(dest/"audit.json",dict(code=digest(Path(__file__)),source=digest(src/"complete.json"),
        seconds=done["seconds"],runs=len(logs),failures=sum(r["failed"] for r in logs),
        collisions=0,teleports=0,hashes={f:digest(dest/f) for f in ("runs.csv","origins.csv")}))


if __name__=="__main__":
    main(Path(sys.argv[1]))
