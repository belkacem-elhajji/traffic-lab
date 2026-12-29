"""Re-score the same recorded branches across frozen critics."""
from collections import Counter, defaultdict
import csv
from pathlib import Path
import tempfile
import time
import xml.etree.ElementTree as ET

import torch

from research.baseline import ROOT,digest
from research.ddqn import Agent
from research.evaluate import save
from research.phase7.branches import SOURCE, paired
from research.phase7.toy import discounted
from research.phase9.sensitivity import SRC
from research.phase11.core import prefixes, evaluate, cut, mix, swap_pairs
from research.reporting.phase5 import read, export, require

RUN=ROOT/"runs"
BR=RUN/"phase7-3a3l3aem"
PAIRS=RUN/"analysis7-8lsy9f95/pairs.csv"
TEN=RUN/"phase10-sa3b9ayn"
MODELS={8:SRC,10:TEN}
SEEDS=(11,23,37,53,71)
METHODS={"full":1.,"hard":0.,"half":.5,"retain90":.9}


def timeline(folder,t):
    due=Counter(int(float(x.get("depart"))) for x in
                ET.parse(next(folder.glob("*.rou.xml"))).findall("vehicle"))
    dep=Counter(int(float(x.get("depart"))) for x in
                ET.parse(folder/"trips.xml").findall("tripinfo") if float(x.get("depart"))>=0)
    pending=0
    result=[]
    with (folder/"queues.csv").open(newline="") as fp:
        for i,row in enumerate(csv.DictReader(fp)):
            pending+=due[i]-dep[i]
            require(pending>=0 and int(row.pop("end_s"))==i+1,"Clock")
            if i>=t:
                result.append(-(pending+sum(map(int,row.values())))/100)
            if len(result)==600:
                break
    require(len(result)==600,"Short reference")
    return result


def branches():
    with PAIRS.open(newline="") as f:
        rows=list(csv.DictReader(f))
    require(len(rows)==120,"Branches")
    for r in rows:
        t,idx,j=int(r["t"]),int(r["idx"]),r["j"]
        paths=[SOURCE/r["original"],BR/r["branch"]]
        h,s=[read(p/"manifest.json") for p in paths]
        paired(h,s,BR)
        d=int(r["demand"])
        require(2000<=d<=2011 and h["seed"]==10000+d,"Validation")
        require(h["policy"]==f"validation-{r['period']}-{r['seed']}","Model")
        raw=[read(p/(j+"-intervals.json"))[idx:] for p in paths]
        state=raw[0][0]["state"]
        require(state==raw[1][0]["state"] and [a[0]["action"] for a in raw]==[0,1],"Pair")
        arms=[prefixes(a) for a in raw]
        reward=[timeline(p,t) for p in paths]
        for a,b in zip(arms,reward):
            n,v,_,_=a[-1]
            require(n<180 and abs(v-discounted(b[:n]))<1e-6,"Reward reconstruction")
        diff=[b-a for a,b in zip(*reward)]
        ref=discounted(diff)
        require(abs(ref-float(r["delta_r600"]))<1e-6,"Reference")
        info=dict(period=int(r["period"]),source=int(r["seed"]),trace=d,regime=r["regime"],
                  light=j,phase=0 if state[12] else 2,age=30+round(state[-1]*30),t=t,
                  ref=ref,late=discounted(diff[180:]),delay=r["delay_delta"],
                  unfinished=h["unfinished"],switch_unfinished=s["unfinished"])
        yield info,state,arms


def load(folder,p,s):
    file=folder/str(p)/f"seed-{s}-ep-30.pt"
    data=torch.load(file,map_location="cpu",weights_only=True)
    require((data["seed"],data["episode"],data["plan_hash"])==(s,30,digest(folder/"plan.json")),"Model")
    result={}
    for j in ("J1","J2"):
        a=Agent(0)
        require(data[j]["updates"]==2250,"Updates")
        for key in ("online","target"):
            net=getattr(a,key)
            net.load_state_dict(data[j][key],strict=True)
            net.eval().requires_grad_(False)
        result[j]=a
    return result


def probe(models,rows):
    for info,state,arms in rows:
        p,j=info["period"],info["light"]
        for version in MODELS:
            choices={}
            for seed in SEEDS:
                agent=models[version,p,seed][j]
                paths=list(evaluate(agent,arms))
                q=agent.online(torch.tensor(state,dtype=torch.float32))
                choices[seed]=(paths,[cut(x) for x in paths],float(q[1]-q[0]))
            for seed,(paths,own,qgap) in choices.items():
                for donor,(_,indices,_) in choices.items():
                    methods=METHODS if donor==seed else {"shuffle":0.}
                    for name,keep in methods.items():
                        h,s=[mix(path,i,keep) for path,i in zip(paths,indices)]
                        yield dict(**info,version=version,seed=seed,donor=donor,method=name,
                                   qgap=qgap,gap=s[0]-h[0],reward_gap=s[1]-h[1],
                                   hold_s=h[2],switch_s=s[2],hold_discount=h[3],switch_discount=s[3],
                                   mass120=(h[4]+s[4])/2,discounted_s=(h[5]+s[5])/2,
                                   changed=int(own!=indices))


def training(models,plan):
    # Same underlying Phase 8 logged states for both vintages.
    for path in sorted(SRC.glob("train-*/manifest.json")):
        r=read(path)
        ep=r["seed"]-10999
        if ep not in (16,21,26,30):
            continue
        _,p,s=r["policy"].split("-")
        p,s=int(p),int(s)
        c=plan["cases"][ep-1]
        require(r["status"]=="ok" and c["seed"]==r["seed"] and
                digest(path.parent/c["route"])==c["sha256"],"Training record")
        for j in ("J1","J2"):
            raw=read(path.parent/(j+"-intervals.json"))
            n=min(len(raw),96)
            starts=[i*len(raw)//n for i in range(n)]
            windows=[prefixes(raw[k:k+120]) for k in starts]
            for v in MODELS:
                groups=defaultdict(list)
                for k,seq in zip(starts,evaluate(models[v,p,s][j],windows)):
                    x=raw[k]
                    groups[x["action"],0 if x["state"][12] else 2].append((k,seq))
                for (action,phase),g in groups.items():
                    ids,paths=zip(*g)
                    donors=defaultdict(list)
                    for a,b,i,l in swap_pairs(paths):
                        donors[a].append(i)
                        donors[b].append(l)
                    for index,path_i in enumerate(paths):
                        full=path_i[-1]
                        hard=path_i[cut(path_i)]
                        ds=donors[index]
                        yield dict(version=v,seed=s,period=p,episode=ep,regime=c["regime"],
                                   light=j,phase=phase,action=action,start=ids[index],
                                   full_s=full.seconds,hard_s=hard.seconds,full=full.target,
                                   hard=hard.target,partners=len(ds),
                                   control_sum=sum(path_i[i].target for i in ds),
                                   control_s_sum=sum(path_i[i].seconds for i in ds))


@torch.inference_mode()
def main():
    start=time.monotonic()
    torch.set_num_threads(1)
    out=Path(tempfile.mkdtemp(dir=RUN,prefix="phase11-"))
    print(out,flush=True)
    for k,m in read(ROOT/"legacy/manifest.json").items():
        require(digest(Path.home()/k)==m["sha256"],"Legacy")
    plan=read(SRC/"plan.json")
    require(plan["cases"]==read(TEN/"plan.json")["cases"] and
            plan["seeds"]==list(SEEDS),"Protocol")
    for folder in (*MODELS.values(),SOURCE):
        require(digest(folder/"plan.json")==read(folder/"complete.json")["plan_hash"],"Plan")
    for name,h in plan["code"].items():
        require(digest(ROOT/"research"/name)==h,"Core")
    checks={str(f.relative_to(RUN)):digest(f) for folder in MODELS.values()
            for f in folder.glob("*/*-ep-30.pt")}
    require(len(checks)==20,"Checkpoints")
    models={(v,p,s):load(f,p,s) for v,f in MODELS.items() for p in (250,1000) for s in SEEDS}
    records=list(probe(models,branches()))
    require(len(records)==9600,"Missing probes")
    export(out/"targets.csv",records)
    logs=list(training(models,plan))
    require(len({(r["episode"],r["seed"],r["period"]) for r in logs})==40,"Missing logs")
    export(out/"replay.csv",logs)
    save(out/"audit.json",dict(seconds=time.monotonic()-start,models=checks,pairs=digest(PAIRS),
                               code={k:digest(Path(__file__).with_name(k)) for k in ("core.py","pilot.py")}))
    print(len(records),len(logs))


if __name__=="__main__":
    main()
