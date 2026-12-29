"""Audit already-recorded own-policy continuations. Never fit a model."""
from pathlib import Path
import tempfile
import sys
import time

import torch

from research.baseline import digest
from research.ddqn import GAMMA
from research.evaluate import save
from research.phase6.report import diagnostics
from research.phase9.sensitivity import margins
from research.phase11.pilot import load
from research.phase12.pilot import (RUN,MODELS,SEEDS,PERIODS,BASELINES,verify_pair,
                                    design,eligible,timeout_only)
from research.reporting.phase5 import read,require,export,METRICS
from research.train import weights


def discounted(steps):
    t,total=0,0.
    for step in steps:
        require(step["seconds"]>0,"Duration")
        total+=GAMMA**t*step["reward"]
        t+=step["seconds"]
    return t,total


def split(raw,complete):
    n=0
    for i,step in enumerate(raw):
        n+=step["seconds"]
        if n>=120 or step["successor"] is None:
            break
    require(n>=120 or (complete and step["successor"] is None),"Censored prefix")
    require((raw[-1]["successor"] is None)==complete,"Terminal mismatch")
    _,prefix=discounted(raw[:i+1])
    if step["successor"] is not None:
        require(i+1<len(raw) and step["successor"]==raw[i+1]["state"],"Endpoint")
    rest=discounted(raw[i+1:])[1] if complete else None
    return n,prefix,step["successor"],rest


def endpoint(agent,raw,complete):
    n,prefix,state,rest=split(raw,complete)
    initial=agent.online(torch.tensor(raw[0]["state"],dtype=torch.float32))
    online=target=0.
    if state is not None:
        x=torch.tensor(state,dtype=torch.float32)
        q=agent.online(x)
        online=float(q.max())
        target=float(agent.target(x)[q.argmax()])
    discount=GAMMA**n
    actual=prefix+discount*rest if complete else None
    if complete:
        require(abs(actual-discounted(raw)[1])<1e-6,"Decomposition")
    return dict(seconds=n,prefix=prefix,discount=discount,online=online,target=target,
                remainder=rest,tail=discount*rest if complete else None,
                boot=discount*target,live_boot=discount*online,
                backup=prefix+discount*target,live_backup=prefix+discount*online,
                actual=actual,q=float(initial[raw[0]["action"]]))


def verify_actions(folder,r,agents,c,action):
    info=r["adapter"]
    change=info["change"]
    n=0
    for j,a in agents.items():
        ctrl=info[j]
        require(ctrl["before"]==ctrl["after"]==weights(a) and ctrl["updates"]==2250 and
                ctrl["epsilon_end"]==ctrl["random_actions"]==0,"Frozen")
        data=read(folder/(j+"-intervals.json"))
        greedy=(margins(a,[x["state"] for x in data])>0).int().tolist()
        n+=len(data)
        if j==c["light"]:
            idx=change["idx"]
            require(greedy[idx]==change["greedy"] and
                    eligible(c,change["t"],j,data[idx]["state"]),"Anchor")
            greedy[idx]=action
            raw=data[idx:]
            if not r["unfinished"]:
                require(discounted(raw)[0]==r["end_s"]-change["t"],"Clearance")
        require(greedy==[x["action"] for x in data],"Non-greedy continuation")
    return raw,n


def differences(h,s):
    return {k:None if h[k] is None or s[k] is None else s[k]-h[k]
            for k in ("q","prefix","boot","live_boot","backup","live_backup","actual","tail")}


def outcome(folder,r,c):
    require(r["status"]=="ok" or timeout_only(r),"Unexpected failure")
    require(digest(folder/c["route"])==c["sha"],"Demand")
    diag=diagnostics(folder,{k:v for k,v in r.items() if k!="adapter"})
    return dict(status=r["status"],scheduled=r["scheduled"],arrived=r["arrived"],
                pending=r["scheduled"]-r["departed"],end_s=r["end_s"],
                completion_pct=100*r["arrived_at_horizon"]/r["scheduled"],
                teleports=r["teleports"],collision_samples=r["collision_samples"],
                mean_green_s=diag["mean_green_s"],at_cap_pct=diag["forced_pct"],
                **{k:r.get(k) for k in METRICS if k!="completion_pct"})


@torch.inference_mode()
def analyze(src):
    start=time.monotonic()
    torch.set_num_threads(1)
    plan=read(src/"design.json")
    done=read(src/"complete.json")
    require(digest(src/"design.json")==done["design"] and
            digest(Path(__file__).with_name("pilot.py"))==plan["driver"],"Design")
    dest=Path(tempfile.mkdtemp(dir=RUN,prefix="analysis12-"))
    print(dest,flush=True)
    records,signatures={},{}
    for file in sorted(src.glob("*/manifest.json")):
        r=read(file)
        if r["seed"]==42:
            continue
        key=r["seed"],r["policy"]
        sig=[r[k] for k in ("scheduled","inputs","config","code","arguments","sumo","python")]
        require(key not in records and signatures.setdefault(key[0],sig)==sig,"Pairing")
        records[key]=r
    require(len(records)==528,"Coverage")
    models={}
    for v,f in MODELS.items():
        for p in PERIODS:
            for s in SEEDS:
                path=f/str(p)/f"seed-{s}-ep-30.pt"
                require(digest(path)==plan["models"][str(path.relative_to(RUN))],"Weights")
                models[v,p,s]=load(f,p,s)
    arms,pairs,traffic=[],[],[]
    verified=0
    for c,expected in zip(plan["cases"],design(),strict=True):
        require(all(c[k]==val for k,val in expected.items()),"Assignment")
        case=dict(trace=c["trace"],regime=c["regime"],light=c["light"],phase=c["phase"])
        for label in ("fixed30",*BASELINES):
            r=records[c["seed"],label]
            traffic.append(dict(**case,method=label,seed=0,folder=r["folder"],
                                **outcome(src/r["folder"],r,c)))
        for (v,p,s),agents in models.items():
            label=dict(**case,version=v,period=p,seed=s)
            both=[records[c["seed"],f"own-{v}-{p}-{s}-{a}"] for a in range(2)]
            verify_pair(src,c,*both)
            change=both[0]["adapter"]["change"]
            for a,r in enumerate(both):
                path=src/r["folder"]
                raw,count=verify_actions(path,r,agents,c,a)
                verified+=count
                result=outcome(path,r,c)
                arms.append(dict(**label,**change,action=a,folder=r["folder"],**result,
                                 **endpoint(agents[c["light"]],raw,r["status"]=="ok")))
                if change["greedy"]==a:
                    traffic.append(dict(**case,method=f"p{v}_{p}",seed=s,folder=r["folder"],**result))
            h,b=arms[-2:]
            gap=differences(h,b)
            require((gap["q"]>0)==bool(change["greedy"]),"Online ranking")
            delay=None if gap["actual"] is None else b["mean_delay_s"]-h["mean_delay_s"]
            pairs.append(dict(**label,**change,**gap,delay=delay,
                              hold_left=h["unfinished"],switch_left=b["unfinished"],
                              hold_s=h["seconds"],switch_s=b["seconds"]))
        print("Audited",c["trace"],flush=True)
    export(dest/"arms.csv",arms)
    export(dest/"pairs.csv",pairs)
    export(dest/"traffic.csv",traffic)
    save(dest/"audit.json",dict(**done,decisions=verified,analysis_s=time.monotonic()-start,
                                audit=digest(Path(__file__))))
    print(dest)


if __name__=="__main__":
    analyze(Path(sys.argv[1]))
