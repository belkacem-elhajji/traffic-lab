"""Audit training and frozen paired validation from raw SUMO artifacts."""
from pathlib import Path
import tempfile
import sys
import time
from statistics import mean
import torch
from research.phase47 import pilot as p
from research.phase47.pilot import (ROOT,OLD,read,save,digest,require,weights,SEEDS,BASE,a,load)
from bisect import bisect_left
from research.signals import validate_network
from research.baseline import NET
from research.phase40.audit import trips,export
from research.evaluate import p95
from research.demand import ORIGINS


def rewards(path,events,data,due,m):
    q = load(path/"queues.csv")
    groups = validate_network(path/NET)
    starts = sorted(d for d,_ in due.values())
    done = sorted(float(x["arrival"]) for x in data if float(x["arrival"])>=0)
    for j in ("J1","J2"):
        lanes = [l for h in (0,2) for l in groups[j,h]]
        sums = {l:[0] for l in lanes}
        for sample in q:
            for l in lanes:
                sums[l].append(sums[l][-1]+int(sample[l]))
        seq = [e for e in events if e["light"]==j]
        for i,e in enumerate(seq):
            t = e["t"]
            end = seq[i+1]["t"] if i+1<len(seq) else m["end_s"]
            raw = 0.
            for u in range(t,end):
                outstanding = bisect_left(starts,u+1)-bisect_left(done,u+1)
                stopped = sum(int(q[u][l]) for l in lanes)
                worst = max(min(int(q[u][l]),(sums[l][u+1]-sums[l][max(0,u-119)])/min(u+1,120)) for l in lanes)
                raw -= a.GAMMA**(u-t)*(outstanding+2*stopped+2*worst)/10000
            expected = raw*sum(a.GAMMA**k for k in range(33))/sum(a.GAMMA**k for k in range(end-t))
            if end==6000:
                expected -= a.GAMMA**(end-t)*120*m["unfinished"]/10000
            require(abs(expected-e["return"])<1e-7,"Reward")


def score(m,data,due):
    done = {v["id"]:v for v in data if float(v["arrival"])>=0}
    entered = {v["id"]:float(v["depart"]) for v in data if float(v["depart"])>=0}
    require(len(done)==m["arrived"]==len(due)-m["unfinished"] and len(entered)==m["departed"]
            and done.keys()<=entered.keys()<=due.keys(),"Accounting")
    rows = []
    for origin in ("network",*ORIGINS):
        ids = [i for i in due if origin=="network" or due[i][1]==origin]
        completed = [done[i] for i in ids if i in done]
        loss = [float(v["departDelay"])+float(v["timeLoss"]) for v in completed]
        missing = len(ids)-len(loss)
        r = dict(origin=origin,n=len(ids),failed=int(missing>0),unfinished=missing,
            pending=sum(i not in entered for i in ids),
            completion=100*sum(float(v["arrival"])<1500 for v in completed)/len(ids),
            burden=mean((float(done[i]["arrival"]) if i in done else 6000)-due[i][0] for i in ids),
            entry=mean(entered.get(i,6000)-due[i][0] for i in ids),
            delay=None if missing else mean(loss),tail=None if missing else p95(loss))
        if not m["unfinished"]:
            expected = m["mean_delay_s"] if origin=="network" else m["origin_delay"][origin]["mean_s"]
            require(abs(r["delay"]-expected)<.0001,"Trip delay")
        rows.append(r)
    require(round(rows[0]["completion"]*len(due)/100)==m["arrived_at_horizon"],"Horizon")
    return rows


def inspect(src,plan,kind,s,refs):
    name = kind+str(s) if s else kind
    obj = read(src/f"{name}-done.json")
    cases = [c for c in plan["cases"] if kind=="new" or c["split"]=="validation"]
    logs,roads = [],[]
    if kind=="new":
        models = {n:p.restore(src/f"seed{s}-{n}.pt",obj["snapshots"][str(n)],src/"plan.json",s,n)
                  for n in (0,10,20,30)}
        before = weights(models[0])
        require(before==weights(a.Agent(s))!=weights(models[30]),"Initialization")
        model = models[30]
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
        if kind!="new":
            old = archived[t]
            require(all(old["hashes"][f]==r["hashes"][f] for f in ("queues.csv","signals.csv"))
                    and data==trips((OLD/file).parent/old["folder"]),"Reference replay")
        sig = load(path/"signals.csv")
        require(len(sig)==2*m["end_s"] and all(30<=int(x["age_before"])<=60 for x in sig
                if x["applied"] in ("switch","forced_switch")),"Green timing")
        common = dict(arm=kind,seed=s,trace=t,regime=c["regime"],split=c["split"])
        results = score(m,data,a.schedule(path/c["route"]))
        roads.extend(dict(**common,**o) for o in results[1:])
        row = dict(**common,**results[0],folder=r["folder"],seconds=m["wall_s"],queue=m["p95_network_queue"],
                   stopped=m.get("mean_stopped_s"),loss=r.get("loss"),updates=r.get("updates"),
                   copies=r.get("copies"),epsilon=r.get("epsilon"),random=r.get("explored"),
                   decisions=r.get("decisions"),before=r.get("before"),after=r.get("after"))
        if s:
            events = read(path/"decisions.json")
            p.verify(sig,events,m["end_s"])
            v = m["adapter"]
            require(before==v["weights"]==r["before"] and v["epsilon"]==(p.epsilon(ep) if train else 0)
                    and v["random"]==r["explored"]==sum(e["random"] for e in events),"Continuity")
            if kind=="new":
                rewards(path,events,data,a.schedule(path/c["route"]),m)
            if train:
                require(r["updates"]==64*ep and r["copies"]==64*ep//200 and
                        (ep not in models or weights(models[ep])==r["after"]),"Training")
            else:
                require(not v["random"] and r["after"]==before==weights(model),"Frozen")
                if kind=="new":
                    require(r["updates"]==1920 and v["updates"]==1920,"Final model")
                with torch.no_grad():
                    pred = model.online(torch.tensor([e["state"] for e in events])).argmax(1)
                require(pred.tolist()==[e["index"] for e in events],"Greedy decisions")
            before = r["after"]
        logs.append(row)
    return logs,roads


def main(src):
    p.configure()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="audit48-"))
    print(dest,flush=True)
    plan = read(src/"plan.json")
    require(plan["mode"]=="campaign" and plan["cases"]==read(OLD/"plan.json")["cases"] and
            all(digest(ROOT/f)==h for f,h in plan["code"].items()) and
            read(src/"gate.json")["status"]=="passed","Plan")
    jobs = [(k,s) for k in ("new","B") for s in SEEDS]+[(k,0) for k in BASE]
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
