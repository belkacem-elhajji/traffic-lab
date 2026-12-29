"""Audit paired outcomes, pressure representation and replay coverage."""
from pathlib import Path
import sys
import tempfile
import time
import torch

from research.baseline import digest
from research.ddqn import Agent
from research.evaluate import save
from research.phase7.branches import imbalance
from research.phase7.toy import discounted
from research.phase8.pilot import windows
from research.phase9.exploration import costs
from research.phase9.report import read_rows
from research.phase12.audit import discounted as total
from research.phase13.replay import inputs,checkpoint
from research.phase14.pilot import data_for
from research.phase16.core import analytic,gap,features,controls,bins,coverage,support_sets
from research.phase16.own import TRAIN,ARCHIVE,VALID,SEEDS,ARMS,RUN
from research.reporting.phase5 import export,require,read
from research.train import weights


def networks():
    models={}
    for x in read_rows(TRAIN/"snapshots.csv"):
        if x["update"]!=750:
            continue
        arm,s,j=x["arm"],int(x["seed"]),x["light"]
        path=TRAIN/arm/f"{s}-{j}-750.pt"
        require(digest(path)==x["sha"],"Snapshot")
        a=Agent(0)
        a.online.load_state_dict(torch.load(path,weights_only=True,map_location="cpu")["online"],strict=True)
        a.online.eval().requires_grad_(False)
        require(weights(a)==x["weights"],"Weights")
        models[arm,s,j]=a
    require(len(models)==30,"Models")
    return models


def witness(j,states,net):
    pred=net(torch.tensor(states,dtype=torch.float32)).argmax(1).tolist()
    truth=[controls(j,x)[0] for x in states]
    require(all(b==int(gap(s)>0) for b,s in zip(pred,states)),"Analytic construction")
    return sum(a!=b for a,b in zip(pred,truth))


def replay(dest,net):
    checks,records=inputs()
    plan=read(TRAIN/"plan.json")
    data={}
    rows=[]
    for seed in SEEDS:
        init=checkpoint(8,250,seed,15,checks)
        for j in ("J1","J2"):
            raw,sha,before,_=data_for(records,seed,j,init[j])
            meta=next(r for r in plan["inputs"] if (r["seed"],r["light"])==(seed,j))
            require(sha==meta["raw"] and before==meta["initial"],"Replay inputs")
            states=[x.state for x in raw]
            require(witness(j,states,net)==0,"Pressure reconstruction on replay")
            data[seed,j]=support_sets(states,[x.action for x in raw])
            full=list(windows(raw))
            long=list(windows(raw,240))
            require(len(full)==len(raw)==len(long),"Windows")
            episode=1
            for i,x in enumerate(raw):
                s=x.state
                rows.append(dict(seed=seed,light=j,episode=episode,phase=0 if s[12] else 2,
                                 age=30+round(s[-1]*30),action=x.action,pressure=gap(s),
                                 imbalance=imbalance(s),group=bins(imbalance(s)),initial=x.reward,
                                 cost_one_second=x.reward if x.seconds==1 else None,
                                 seconds=x.seconds,full=full[i].reward,full_s=full[i].seconds,
                                 long=long[i].reward,long_s=long[i].seconds,
                                 state=" ".join(map(str,features(s)))))
                episode+=int(x.successor is None)
            require(episode==17,"Replay episodes")
    export(dest/"training.csv",rows)
    return data


def complete(path,c,k):
    r=read(path/"manifest.json")
    require(r["seed"]==c["seed"] and digest(path/c["route"])==c["sha"],"Demand")
    row=dict(folder=path.name,trace=k["trace"],status=r["status"],unfinished=r["unfinished"],
             collisions=r["collision_samples"],teleports=r["teleports"],delay=r.get("mean_delay_s"),
             completion=100*r["arrived_at_horizon"]/r["scheduled"])
    return row


def paired_outcomes(k,paths,c):
    meta=[complete(p,c,k) for p in paths]
    raw=[read(p/(k["light"]+"-intervals.json"))[k["idx"]:] for p in paths]
    state=raw[0][0]["state"]
    require(state==raw[1][0]["state"] and [a[0]["action"] for a in raw]==[0,1],"Action")
    if any(x["unfinished"] for x in meta):
        return state,None,meta
    outcomes=[]
    for path,steps,m in zip(paths,raw,meta):
        per=costs(path,c["route"])[k["t"]:]
        n,reward=total(steps)
        require(len(per)==n and abs(reward-discounted(per))<1e-6,"Rewards")
        outcomes.append(dict(actual=reward,undiscounted=sum(per),common120=discounted(per[:120]),
                             common240=discounted(per[:240]),first=steps[0]["reward"],
                             delay=m["delay"],completion=m["completion"]))
    return state,{f:outcomes[1][f]-v for f,v in outcomes[0].items()},meta


def predictor(rows,models,s,info,seed,arm):
    q=models[arm,seed,info["light"]].online(torch.tensor(s,dtype=torch.float32))
    rows.append(dict(**info,arm=arm,seed=seed,q=float(q[1]-q[0]),agent=int(q.argmax())))


@torch.inference_mode()
def main(common,own):
    start=time.monotonic()
    torch.set_num_threads(1)
    dest=Path(tempfile.mkdtemp(dir=RUN,prefix="analysis16-"))
    print(dest,flush=True)
    require(digest(common/"design.json")==read(common/"complete.json")["design"] and
            digest(TRAIN/"plan.json")==read(own/"complete.json")["source"],"Lineage")
    models=networks()
    net=analytic()
    data=replay(dest,net)
    rows,decisions,support,logs=[],[],[],{}
    for panel,folder in (("pressure",common),("own",own)):
        cases={x["trace"]:x for x in read((common if panel=="pressure" else VALID)/"design.json")["cases"]}
        for ix,k in enumerate(read(folder/"pairs.json")):
            if panel=="pressure":
                paths=[common/k[x] for x in ("hold","switch")]
            else:
                paths=[ARCHIVE/k["original"],own/k["opposite"]]
                if k["greedy"]:
                    paths.reverse()
            s,diff,meta=paired_outcomes(k,paths,cases[k["trace"]])
            for m in meta:
                logs[m["folder"]]=m
            if diff is None:
                continue
            j=k["light"]
            pressure,actuated=controls(j,s)
            require(witness(j,[s],net)==0 and pressure==k.get("pressure",pressure),"Rule")
            info=dict(panel=panel,id=ix,trace=k["trace"],regime=k["regime"],light=j,phase=k["phase"],
                      t=k["t"],imbalance=imbalance(s),group=bins(imbalance(s)),pressure_gap=gap(s),
                      pressure=pressure,actuated=actuated,**diff)
            rows.append(dict(**info,state=" ".join(map(str,features(s)))))
            for seed in (SEEDS if panel=="pressure" else [k["seed"]]):
                matrix,actions=data[seed,j][tuple(s[12:])]
                for radius in (0,4,12):
                    support.append(dict(panel=panel,id=ix,trace=k["trace"],seed=seed,
                                        regime=k["regime"],light=j,phase=k["phase"],radius=radius,
                                        **coverage(matrix,actions,s,radius)))
                for arm in (ARMS if panel=="pressure" else [k["arm"]]):
                    predictor(decisions,models,s,info,seed,arm)
                    if panel=="own":
                        require(decisions[-1]["agent"]==k["greedy"],"Frozen action")
        print(panel,len(rows),flush=True)
    require(len(logs)==420,"Outcomes")
    for name,g in dict(branches=rows,decisions=decisions,support=support,logs=list(logs.values())).items():
        export(dest/(name+".csv"),g)
    save(dest/"audit.json",dict(seconds=time.monotonic()-start,source=digest(TRAIN/"plan.json"),
         common=read(common/"complete.json"),own=read(own/"complete.json"),code=digest(Path(__file__)),
         core=digest(Path(__file__).with_name("core.py"))))
    print("Verified",dest)


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
