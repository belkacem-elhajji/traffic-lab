"""Reconstruct sample identities without executing optimizer steps."""
import random
from pathlib import Path
import tempfile
import time

import numpy as np
import torch

from research.baseline import ROOT,digest
from research.ddqn import Agent,Transition,BATCH
from research.evaluate import save
from research.phase7.branches import SOURCE
from research.phase8.pilot import windows
from research.phase9.exploration import flags,replay_counts
from research.phase9.report import read_rows
from research.phase9.sensitivity import margins
from research.phase11.core import prefixes,cut,evaluate
from research.phase11.pilot import RUN,MODELS,SEEDS
from research.reporting.phase5 import read,export,require
from research.train import weights

VALID=RUN/"phase12-_ls4rr_5"
DATA=RUN/"analysis12-qv3yxykq"
EPISODES=(15,20,25,30)


def checkpoint(version,period,seed,ep,checks):
    folder=SOURCE if ep==15 else MODELS[version]
    file=(folder if ep==15 else folder/str(period))/f"seed-{seed}-ep-{ep}.pt"
    key=str(file.relative_to(RUN))
    sha=digest(file)
    require(checks.setdefault(key,sha)==sha,"Checkpoint changed")
    data=torch.load(file,map_location="cpu",weights_only=True)
    require((data["seed"],data["episode"],data["plan_hash"])==
            (seed,ep,digest(folder/"plan.json")),"Labels")
    return data


def model(d):
    agent=Agent(0)
    for k in ("online","target"):
        net=getattr(agent,k)
        net.load_state_dict(d[k],strict=True)
        net.eval().requires_grad_(False)
    return agent


def counts(rng,size):
    first=random.Random()
    first.setstate(rng)
    indices=first.sample(range(size),BATCH)
    hits,state=replay_counts(rng,[size])
    freq=np.array([hits[i] for i in range(size)])
    require(freq.sum()==150*BATCH,"Draw count")
    return freq,state,indices


def pct(w,mask):
    return float(100*w[mask].sum()/w.sum())


def mix(w,actions,warm,age30,source):
    return dict(n=int(w.sum()),hold=pct(w,actions==0),warm=pct(w,warm),age30=pct(w,age30),
                hold30=pct(w*age30,actions==0),surge=pct(w,source%3==2),
                directional=pct(w,source%3==1),light_demand=pct(w,source%3==0))


def first_probe(label,a,raw,indices):
    # Both estimators on precisely the same rows before any optimizer step.
    paths=[prefixes(raw[k:k+120]) for k in indices]
    for k,path in zip(indices,evaluate(a,paths)):
        x=raw[k]
        i=cut(path)
        q=float(a.online(torch.tensor(x["state"],dtype=torch.float32))[x["action"]])
        yield dict(**label,index=k,action=x["action"],age30=int(x["state"][-1]==0),q=q,
                   hard_s=path[i].seconds,full_s=path[-1].seconds,
                   hard_r=path[i].reward,full_r=path[-1].reward,
                   hard=path[i].target,full=path[-1].target)


def run_series(v,p,s,j,blocks,records,first,behavior,composition,log):
    label=dict(version=v,period=p,seed=s,light=j)
    start=blocks[15][j]
    warm=[Transition(*x) for x in start["replay"]]
    buf=[(x.state,x.action,x.reward,x.seconds,x.successor) for x in windows(warm)]
    require(len(buf)==len(warm) and len(buf)>=2048,"Warm replay")
    source=[]
    ep=0
    for x in warm:
        source.append(ep)
        ep+=int(x.successor is None)
    require(ep==15,"Warm episodes")
    state=start["rng"]
    for ep in range(16,31):
        r,path=records[v,p,s,ep]
        info=r["adapter"][j]
        raw=read(path/(j+"-intervals.json"))
        randoms=flags(s,j,ep-1,info["epsilon_end"],raw)
        require(len(raw)==info["windows"] and sum(randoms)==info["random_actions"],"Actions")
        if ep-1 in EPISODES:
            a=model(blocks[ep-1][j])
            require(weights(a)==info["before"],"Rollout weights")
            greedy=(margins(a,[x["state"] for x in raw])>0).int().tolist()
            require(all(z or x["action"]==g for z,x,g in zip(randoms,raw,greedy)),"Greedy choices")
        for age in ("all","30"):
            chosen=[x for z,x in zip(randoms,raw) if not z and (age=="all" or x["state"][-1]==0)]
            behavior.append(dict(**label,episode=ep,age=age,calls=len(raw),random=sum(randoms),
                                 greedy=len(chosen),holds=sum(x["action"]==0 for x in chosen)))
        additions=[Transition(tuple(x["state"]),x["action"],x["reward"],x["seconds"],
                               None if x["successor"] is None else tuple(x["successor"])) for x in raw]
        items=list(windows(additions))
        buf.extend((x.state,x.action,x.reward,x.seconds,x.successor) for x in items)
        source.extend([ep-1]*len(items))
        require(len(buf)==info["replay_size"]==len(source),"Replay size")
        freq,state,indices=counts(state,len(buf))
        if ep==16:
            first.extend(first_probe(label,a,[vars(x) for x in warm]+raw,indices))
        src=np.asarray(source)
        actions=np.array([x[1] for x in buf])
        age30=np.array([x[0][-1]==0 for x in buf])
        for kind,w in (("draw",freq),("buffer",np.ones(len(buf),dtype=int)),
                       ("new",(src==ep-1).astype(int))):
            composition.append(dict(**label,episode=ep,kind=kind,
                                    **mix(w,actions,src<15,age30,src)))
        if ep in EPISODES:
            d=blocks[ep][j]
            require(state==d["rng"] and buf==d["replay"] and d["updates"]==150*(ep-15),
                    "Random stream or replay mismatch")
            require(weights(model(d))==read(path/"learning.json")["agents"][j]["after"],"Ledger")
            log.append(dict(**label,episode=ep,updates=d["updates"],size=len(buf)))


def bank_rows(v,p,s,j,blocks,bank):
    entries=[r for r in bank if r[1]==p and r[2]==s and r[3]==j]
    states=torch.tensor([x[-1] for x in entries],dtype=torch.float32)
    for ep in EPISODES:
        a=model(blocks[ep][j])
        q=a.online(states)
        target=a.target(states)
        for i,(origin,period,seed,light,regime,phase,trace,ref,state) in enumerate(entries):
            hold,switch=q[i].tolist()
            if abs(switch-hold)<.001:
                hold,switch=a.online(states[i]).tolist()
            if ep==30 and origin==v:
                require(abs(hold-ref)<.002,"Final anchor")
            yield dict(version=v,period=p,seed=s,light=j,origin=origin,regime=regime,phase=phase,
                       trace=trace,episode=ep,hold=hold,switch=switch,gap=switch-hold,
                       target_gap=float(target[i,1]-target[i,0]))


def anchors():
    require(digest(VALID/"design.json")==read(VALID/"complete.json")["design"],"Validation design")
    rows=read_rows(DATA/"arms.csv")
    require(len(rows)==480,"Arms")
    for x in rows:
        if x["action"]:
            continue
        j=x["light"]
        r=read(VALID/x["folder"]/(j+"-intervals.json"))[int(x["idx"])]
        state=r["state"]
        require(state[-1]==0 and 2120<=x["trace"]<=2131,"Age")
        yield (int(x["version"]),int(x["period"]),int(x["seed"]),j,x["regime"],
               int(x["phase"]),int(x["trace"]),x["q"],state)


def inputs():
    for k,m in read(ROOT/"legacy/manifest.json").items():
        require(digest(Path.home()/k)==m["sha256"],"Archive")
    checks=read(VALID/"design.json")["models"]
    records={}
    for v,f in MODELS.items():
        plan=read(f/"plan.json")
        require(digest(f/"plan.json")==read(f/"complete.json")["plan_hash"],"Plan")
        for k,sha in plan["code"].items():
            require(digest(ROOT/"research"/k)==sha,"Code")
        for s in SEEDS:
            checks[str((SOURCE/f"seed-{s}-ep-15.pt").relative_to(RUN))]=plan["warm_hash"][str(s)]
        for path in f.glob("train-*/manifest.json"):
            r=read(path)
            _,p,s=r["policy"].split("-")
            ep=r["seed"]-10999
            require(16<=ep<=30 and r["status"]=="ok" and
                    r["inputs"][plan["cases"][ep-1]["route"]]==plan["cases"][ep-1]["sha256"],"Training")
            records[v,int(p),int(s),ep]=r,path.parent
    require(len(records)==300,"Rollouts")
    return checks,records


@torch.inference_mode()
def main():
    start=time.monotonic()
    torch.set_num_threads(1)
    dest=Path(tempfile.mkdtemp(dir=RUN,prefix="phase13-"))
    print(dest,flush=True)
    checks,records=inputs()
    bank=list(anchors())
    drift,first,behavior,composition,log=[],[],[],[],[]
    for s in SEEDS:
        for p in (250,1000):
            for v in MODELS:
                blocks={ep:checkpoint(v,p,s,ep,checks) for ep in EPISODES}
                for j in ("J1","J2"):
                    run_series(v,p,s,j,blocks,records,first,behavior,composition,log)
                    drift.extend(bank_rows(v,p,s,j,blocks,bank))
        print(s,flush=True)
    for key,rows in dict(drift=drift,first=first,behavior=behavior,composition=composition,
                         verification=log).items():
        export(dest/(key+".csv"),rows)
    save(dest/"audit.json",dict(seconds=time.monotonic()-start,models=checks,code=digest(Path(__file__))))
    print(dest)


if __name__=="__main__":
    main()
