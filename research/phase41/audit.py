"""Verify the three reward arms from raw evidence, then score common validation."""
import sys
import tempfile
import time
from pathlib import Path
from statistics import mean
import torch
from research.phase41 import pilot as p
from research.phase41.pilot import ARMS,OLD
from research.phase40.audit import (a,SEEDS,BASE,ROOT,read,save,digest,require,configure,weights,
    timeout_only,export,interval,burden,load,trips,verify,response,checkpoint,policy_name,METRICS)
from research.phase40.probe import contrast
from research.baseline import INPUT,NET
from research.signals import validate_network


def validate_rewards(path,actions,m,route,data,arm):
    import xml.etree.ElementTree as ET
    from bisect import bisect_left
    from research.signals import validate_network
    groups = validate_network(path/"network2.net.xml")
    schedule = sorted(int(v.get("depart")) for v in ET.parse(path/route).findall("vehicle"))
    done = sorted(float(x["arrival"]) for x in data if float(x["arrival"])>=0)
    entered = sorted(float(x["depart"]) for x in data if float(x["depart"])>=0)
    q = load(path/"queues.csv")
    for j in ("J1","J2"):
        seq = [e for e in actions if e["light"]==j]
        lanes = [k for h in (0,2) for k in groups[j,h]]
        for i,e in enumerate(seq):
            t = e["t"]
            end = seq[i+1]["t"] if i+1<len(seq) else m["end_s"]
            require(e["state"][22]==(bisect_left(schedule,t)-bisect_left(entered,t))/800
                    and e["state"][23]==(bisect_left(schedule,t)-bisect_left(done,t))/1000,"Due")
            total = 0.
            for u in range(t,end):
                outstanding = bisect_left(schedule,u+1)-bisect_left(done,u+1)
                stopped = sum(int(q[u][k]) for k in lanes)
                total -= a.GAMMA**(u-t)*(outstanding+2*stopped)/10000
            def state_cost(v):
                queues = q[v-1]
                # External exit lanes have no downstream intersection and no stopped traffic.
                pressures = [sum(int(queues[l])-sum(int(queues.get(d,0)) for d in ds)/len(ds)
                                for l,ds in groups[j,h].items()) for h in (0,2)]
                return (bisect_left(schedule,v)-bisect_left(done,v)
                        +2*sum(int(queues[l]) for l in lanes)+abs(pressures[0]-pressures[1]))
            dt = end-t
            penalty = a.GAMMA**dt*120*m["unfinished"]/10000 if end==6000 else 0
            require(abs(e["original"]-total+penalty)<1e-7,"Base reward")
            if arm=="B":
                total *= sum(a.GAMMA**i for i in range(33))/sum(a.GAMMA**i for i in range(dt))
            if arm=="C":
                total = (state_cost(t)-state_cost(end))/100
            require(abs(total-penalty-e["return"])<1e-7,"Return")


def inspect(src,s,plan,refs):
    arm = src.name
    obj = read(src/f"{s}-done.json")
    old = read(OLD/f"{s}-done.json")["rows"]
    cases = [c for c in plan["cases"] if s in SEEDS or c["split"]=="validation"]
    require(len(obj["rows"])==len(cases),"Coverage")
    if s in SEEDS:
        models = {ep:checkpoint(src,s,ep,obj["snapshots"]) for ep in (0,10,20,30)}
        prior = weights(models[0])
        require(prior==weights(a.Agent(s)) and prior!=weights(models[30]),"Fresh start")
    rows,events,behavior = [],[],[]
    for c,r in zip(cases,obj["rows"],strict=True):
        path = src/r["folder"]
        if arm=="A":
            ref = old[len(rows)]
            require(all(r["hashes"][k]==ref["hashes"][k] for k in ("signals.csv","queues.csv"))
                    and r.get("after")==ref.get("after") and trips(path)==trips(OLD/ref["folder"]),"Phase40")
        m = read(path/"manifest.json")
        train = c["split"]=="train"
        t,ep = c["trace"],c["episode"]
        require(all(c[k]==r[k] for k in c) and m["policy"]==r["policy"]==policy_name(s)
            and all(digest(path/f)==h for f,h in (r["hashes"]|m["inputs"]).items())
            and m["inputs"][c["route"]]==c["sha"] and m["seed"]==10000+t,"Files")
        cfg = [m[k] for k in ("inputs","config","seed","scheduled","sumo","arguments")]
        require(refs.setdefault(t,cfg)==cfg and (m["status"]=="ok" or timeout_only(m))
            and not m["collision_samples"] and not m["teleports"],"Matched")
        sig = load(path/"signals.csv")
        require(len(sig)==2*m["end_s"],"Signals")
        row = dict(arm=arm if s in SEEDS else s,seed=s,immediate=None,longest=None,trace=t,split=c["split"],regime=c["regime"],policy=r["policy"],scheduled=m["scheduled"],
            pending=m["scheduled"]-m["departed"],failed=int(bool(m["unfinished"])),
            completion_pct=m["arrived_at_horizon"]*100/m["scheduled"],burden=burden(path,m),
            decisions=None,random=None,loss=r.get("loss"),updates=r.get("updates"),epsilon=None)
        pending = set(m.get("unserved_ids",[]))
        data = trips(path)
        entered = [x for x in data if float(x["depart"])>=0]
        require(len(entered)==m["departed"],"Pending")
        pending.difference_update(x["id"] for x in entered)
        require(len(pending)==row["pending"],"Unentered")
        row["entry_wait"] = (sum(float(x["departDelay"]) for x in entered)+
            sum(6000-int(i[1:].split("_")[0]) for i in pending))/m["scheduled"]
        for k in (*METRICS,"arrived","end_s","collision_samples","teleports","wall_s"):
            row.setdefault(k,m.get(k))
        if s in SEEDS:
            v = m["adapter"]
            actions = read(path/"decisions.json")
            verify(sig,actions,m["end_s"])
            validate_rewards(path,actions,m,c["route"],data,arm)
            require(v["arm"]==arm and r["updates"]==a.UPDATES*(ep if train else 30),"Budget")
            row.update(immediate=100*mean(e["index"]==0 for e in actions),
                       longest=100*mean(e["index"]==3 for e in actions))
            require(v["weights"]==prior and v["epsilon"]==(p.epsilon(ep) if train else 0)
                and v["random"]==sum(e["random"] for e in actions),"Continuity")
            prior = r["after"]
            row.update(decisions=len(actions),random=v["random"],epsilon=v["epsilon"])
            if train and ep in models:
                require(weights(models[ep])==prior,"Checkpoint hash")
            if not train:
                require(not v["random"] and prior==weights(models[30]),"Greedy")
                events.extend(dict(e,regime=c["regime"]) for e in actions)
        elif s in ("fixed30","scripted"):
            require(all(int(x["age_before"])==(30 if s=="fixed30" else 42)
                for x in sig if x["applied"]=="switch"),"Fixed duration")
        rows.append(row)
    if events:
        with torch.no_grad():
            for ep,model in models.items():
                values = model.online(torch.tensor([e["state"] for e in events]))
                actions = values.argmax(1).tolist()
                if ep==30:
                    require(actions==[e["index"] for e in events],"Reproduced actions")
                for regime in ("all",*p.REGIMES):
                    for light in ("J1","J2","both"):
                        ids = [i for i,e in enumerate(events) if (light=="both" or light==e["light"])
                            and (regime=="all" or regime==e["regime"])]
                        behavior.append(dict(arm=arm,seed=s,episode=ep,regime=regime,light=light,
                            **response([events[i] for i in ids],[actions[i] for i in ids])))
    return rows,behavior


def probes(src):
    layout = validate_network(INPUT/NET)
    for seed in SEEDS:
        logs = {k:read(src/k/f"{seed}-done.json") for k in ARMS}
        models = {k:checkpoint(src/k,seed,30,o["snapshots"]).online for k,o in logs.items()}
        for regime in p.REGIMES:
            events = [e for r in logs["A"]["rows"] if r["split"]=="validation" and r["regime"]==regime
                      for e in read(src/"A"/r["folder"]/"decisions.json")]
            pairs = [pair for e in events if (pair:=contrast(e,layout))]
            with torch.no_grad():
                for arm,net in models.items():
                    choices = net(torch.tensor([e["state"] for e in events])).argmax(-1).tolist()
                    delta = [a.ACTIONS[g]-a.ACTIONS[r] for g,r in net(torch.tensor(pairs)).argmax(-1).tolist()]
                    yield dict(seed=seed,regime=regime,arm=arm,n=len(events),switches=choices.count(0),
                        longest=choices.count(3),pairs=len(pairs),longer=sum(x>0 for x in delta),
                        shorter=sum(x<0 for x in delta),unchanged=delta.count(0),mean_extra_s=mean(delta))


def summary(rows):
    by = {(r["arm"],r["seed"],r["trace"]):r for r in rows if r["split"]=="validation"}
    def value(arm,s,t,k):
        return by[arm,s if arm in ARMS else arm,t][k]
    for regime in p.REGIMES:
        ids = sorted({t for (_,_,t),r in by.items() if r["regime"]==regime})
        common = [t for t in ids if all(not r["failed"] for (_,_,i),r in by.items() if i==t)]
        for arm in (*ARMS,*BASE):
            panel = [r for (k,_,t),r in by.items() if k==arm and t in ids]
            out = dict(regime=regime,arm=arm,n=len(panel),common=len(common),
                failures=sum(r["failed"] for r in panel),unfinished_total=sum(r["unfinished"] for r in panel))
            for k in (*METRICS,"immediate","longest"):
                traces = common if k in METRICS[:4] else ids
                out[k] = (mean(value(arm,s,t,k) for s in SEEDS for t in traces)
                          if traces and value(arm,SEEDS[0],traces[0],k)!=None else None)
                for ref in (*ARMS,*BASE):
                    if arm not in ARMS or arm==ref or not traces or value(ref,SEEDS[0],traces[0],k)==None:
                        continue
                    matrix = [[value(arm,s,t,k)-value(ref,s,t,k) for t in traces] for s in SEEDS]
                    yield "paired",dict(regime=regime,arm=arm,reference=ref,metric=k,traces=len(traces),
                        **dict(zip(("diff","low","high"),interval(matrix))))
            yield "summary",out


def main(src):
    configure()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="audit41-"))
    print(dest,flush=True)
    plan = read(src/"plan.json")
    require(plan["cases"]==read(OLD/"plan.json")["cases"] and plan["code"]=={
        "pilot.py":digest(Path(p.__file__)),"agent.py":digest(Path(a.__file__))},"Plan")
    refs,rows,behavior = {},[],[]
    start = time.monotonic()
    def wait(file):
        while not file.exists() or time.time()-file.stat().st_mtime<1:
            require(time.monotonic()-start<1800,"Incomplete")
            time.sleep(3)
    for arm,s in [(k,i) for k in ARMS for i in SEEDS]+[("A",s) for s in BASE]:
        wait(src/arm/f"{s}-done.json")
        require(read(src/arm/"plan.json")==plan,"Plan copy")
        r,b = inspect(src/arm,s,plan,refs)
        rows.extend(r)
        behavior.extend(b)
        export(dest/f"{arm}-{s}.csv",r)
        print(arm,s,flush=True)
    wait(src/"complete.json")
    done = read(src/"complete.json")
    require(all(digest(src/f)==h for f,h in done["hashes"].items()) and
            len(rows)==678 and len(refs)==42,"Integrity")
    export(dest/"runs.csv",rows)
    export(dest/"behavior.csv",behavior)
    export(dest/"probes.csv",list(probes(src)))
    results = list(summary(rows))
    for k in ("summary","paired"):
        export(dest/(k+".csv"),[v for name,v in results if name==k])
    save(dest/"audit.json",dict(source=digest(src/"complete.json"),code=digest(Path(__file__)),
        seconds=done["seconds"],runs=len(rows),collisions=sum(r["collision_samples"] for r in rows),
        teleports=sum(r["teleports"] for r in rows)))


if __name__=="__main__":
    main(Path(sys.argv[1]))
