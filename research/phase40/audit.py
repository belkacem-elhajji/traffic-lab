"""Audit all assignments, realized durations and greedy traffic sensitivity."""
import sys
import tempfile
from pathlib import Path
from statistics import mean
from collections import defaultdict,Counter
import torch
from research.phase40 import pilot as p
from research.phase40.pilot import a,SEEDS,BASE,ROOT,read,save,digest,require,configure,weights,timeout_only
from research.reporting.phase5 import export,interval
from research.phase29.audit import burden,load
from research.phase25.replay import trips

METRICS = ("mean_delay_s","p95_delay_s","mean_stopped_s","worst_origin_mean_s","burden",
           "entry_wait","p95_network_queue","completion_pct","unfinished","failed")


def policy_name(s):
    return f"ddqn{s}" if s in SEEDS else s


def verify(sig,events,end):
    starts = [(int(x["t"]),x["light"]) for x in sig if x["age_before"]=="30" and x["legal"]=="hold|switch"]
    require(starts==[(e["t"],e["light"]) for e in events],"Decisions")
    for e in events:
        t,j = e["t"],e["light"]
        d = a.ACTIONS[e["index"]]
        for k in range(min(end-t,d+3)):
            x = sig[2*(t+k)+int(j=="J2")]
            require(int(x["actual"])==(e["phase"]+int(k>=d))%4,"Green or clearance")
            if k<=d:
                require(x["applied"]==("hold" if k<d else "switch"),"Applied")


def validate_rewards(path,actions,m,route,data):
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
            if end==6000:
                total -= a.GAMMA**(end-t)*120*m["unfinished"]/10000
            require(abs(total-e["return"])<1e-7,"Return")


def response(events,indices):
    groups = defaultdict(list)
    for e,i in zip(events,indices,strict=True):
        groups[e["light"],e["phase"],*e["state"][27:]].append(i)
    pressures = defaultdict(lambda:[[],[]])
    for e,i in zip(events,indices,strict=True):
        pressure = e["state"][16]*40
        if abs(pressure)>=2:
            pressures[e["light"],e["phase"],*e["state"][27:]][int(pressure>0)].append(a.ACTIONS[i])
    gaps = [mean(pos)-mean(neg) for neg,pos in pressures.values() if neg and pos]
    pairs = changed = covered = 0
    for g in groups.values():
        n = len(g)
        pairs += n*(n-1)
        changed += n*n-sum(v*v for v in Counter(g).values())
        covered += n if len(set(g))>1 else 0
    return dict(n=len(events),pressure_groups=len(gaps),pressure_delta=mean(gaps) if gaps else None,
        matched_pairs=pairs//2,changed_pairs=changed//2,
        pct_changed=100*changed/pairs if pairs else None,variable_states=covered,
        **{f"green_plus_{d}":indices.count(i) for i,d in enumerate(a.ACTIONS)})


def checkpoint(src,seed,ep,hashes):
    file = src/f"seed{seed}-{ep}.pt"
    require(digest(file)==hashes[str(ep)],"Weights file")
    data = torch.load(file,weights_only=True,map_location="cpu")
    require(data["fields"]==a.FIELDS and data["actions"]==a.ACTIONS and data["seed"]==seed
        and data["plan"]==digest(src/"plan.json") and data["updates"]==ep*a.UPDATES,"Model")
    agent = a.Agent(seed)
    agent.online.load_state_dict(data["online"],strict=True)
    return agent


def inspect(src,s,plan,refs):
    obj = read(src/f"{s}-done.json")
    cases = [c for c in plan["cases"] if s in SEEDS or c["split"]=="validation"]
    require(len(obj["rows"])==len(cases),"Coverage")
    if s in SEEDS:
        models = {ep:checkpoint(src,s,ep,obj["snapshots"]) for ep in (0,10,20,30)}
        prior = weights(models[0])
        require(prior==weights(a.Agent(s)) and prior!=weights(models[30]),"Fresh start")
    rows,events,behavior = [],[],[]
    for c,r in zip(cases,obj["rows"],strict=True):
        path = src/r["folder"]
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
        row = dict(trace=t,split=c["split"],regime=c["regime"],policy=r["policy"],scheduled=m["scheduled"],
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
            validate_rewards(path,actions,m,c["route"],data)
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
                        behavior.append(dict(seed=s,episode=ep,regime=regime,light=light,
                            **response([events[i] for i in ids],[actions[i] for i in ids])))
    return rows,behavior


def summary(rows):
    by = {(r["policy"],r["trace"]):r for r in rows if r["split"]=="validation"}
    for regime in p.REGIMES:
        ids = sorted({t for (_,t),r in by.items() if r["regime"]==regime})
        common = [t for t in ids if all(not r["failed"] for (_,i),r in by.items() if i==t)]
        for group in ("ddqn",*BASE):
            names = [policy_name(s) for s in SEEDS] if group=="ddqn" else [group]
            panel = [by[n,t] for n in names for t in ids]
            out = dict(regime=regime,policy=group,n=len(panel),common=len(common),
                failures=sum(r["failed"] for r in panel),unfinished_total=sum(r["unfinished"] for r in panel))
            for k in METRICS:
                traces = common if k in METRICS[:4] else ids
                out[k] = mean(by[n,t][k] for n in names for t in traces) if traces else None
                if group!="ddqn" and traces:
                    diff = interval([[by[policy_name(s),t][k]-by[group,t][k] for t in traces] for s in SEEDS])
                else:
                    diff = [None]*3
                out[k+"_diff"],out[k+"_lo"],out[k+"_hi"] = diff
            yield out


def main(src):
    configure()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="audit40-"))
    print(dest,flush=True)
    done,plan = read(src/"complete.json"),read(src/"plan.json")
    require(all(digest(src/f)==h for f,h in done["hashes"].items())
        and all(digest(Path(__file__).parent/f)==h for f,h in plan["code"].items()),"Run")
    refs,rows,behavior = {},[],[]
    for s in (*SEEDS,*BASE):
        r,b = inspect(src,s,plan,refs)
        rows.extend(r)
        behavior.extend(b)
    require(len(rows)==258 and len(refs)==42,"Panel")
    export(dest/"runs.csv",rows)
    export(dest/"behavior.csv",behavior)
    export(dest/"summary.csv",list(summary(rows)))
    save(dest/"audit.json",dict(source=digest(src/"complete.json"),code=digest(Path(__file__)),
        seconds=done["seconds"],runs=len(rows),collisions=sum(r["collision_samples"] for r in rows),
        teleports=sum(r["teleports"] for r in rows)))


if __name__=="__main__":
    main(Path(sys.argv[1]))
