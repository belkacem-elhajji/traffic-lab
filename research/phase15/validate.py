"""Evaluate update 750 on archived Phase 12 validation traffic only."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import sys
import tempfile
import time
import torch

from research.baseline import digest
from research.evaluate import evaluate,save
from research.gate import check
from research.phase6.pilot import configure,Trial
from research.phase9.report import read_rows
from research.phase12.audit import outcome
from research.phase12.decompose import service_deltas
from research.phase12.report import service,bootstrap
from research.phase13.replay import DATA,VALID
from research.phase15.pilot import RUN,ARMS,SEEDS
from research.reporting.phase5 import export,read,require
from research.train import LIMIT,Pair,weights
from research.verify_replay import verify_intervals


def group(folder,src,arm,seed,lookup,cases,refs):
    pair=Pair(seed)
    for j,a in pair.agents.items():
        path=src/arm/f"{seed}-{j}-750.pt"
        record=lookup[arm,seed,j]
        require(digest(path)==record["sha"],"Snapshot")
        snap=torch.load(path,weights_only=True,map_location="cpu")
        a.online.load_state_dict(snap["online"],strict=True)
        a.online.requires_grad_(False)
        a.updates=snap["update"]
        require(weights(a)==record["weights"] and a.updates==750,"Weight mismatch")
    rows=[]
    for c in cases:
        require(2120<=c["trace"]<=2131,"Split")
        route=VALID/c["route"]
        require(digest(route)==c["sha"],"Demand")
        trial=Trial(route,pair,"validation",0,250)
        trial.policy_name=f"frozen-{arm}-{seed}"
        r=evaluate(folder,route,c["seed"],trial.policy_name,LIMIT,trial)
        prior=read(VALID/refs[c["trace"]]/"manifest.json")
        for field in ("scheduled","inputs","config","code","arguments","sumo","python","seed"):
            require(r[field]==prior[field],"Unpaired "+field)
        for j,a in pair.agents.items():
            x=r["adapter"][j]
            require(x["before"]==x["after"]==weights(a) and x["random_actions"]==x["epsilon_end"]==0,
                    "Policy drift")
        path=folder/r["folder"]
        if r["status"]=="ok":
            verify_intervals(path,r)
        rows.append(dict(trace=c["trace"],regime=c["regime"],method=arm,seed=seed,
                         folder=r["folder"],**outcome(path,r,c)))
    return rows


def contrasts(rows):
    data={(x["method"],x["seed"],x["trace"]):x for x in rows}
    for ref in ("A","D"):
        for regime in ("light","directional","surge"):
            delta=[]
            for x in rows:
                if x["method"]!="C" or x["regime"]!=regime:
                    continue
                b=data[ref,x["seed"],x["trace"]]
                delta.append(dict(seed=x["seed"],trace=x["trace"],
                                  completion_pct=x["completion_pct"]-b["completion_pct"],
                                  mean_delay_s=None if x["unfinished"] or b["unfinished"] else
                                  x["mean_delay_s"]-b["mean_delay_s"]))
            fields=["completion_pct"]
            if all(x["mean_delay_s"] is not None for x in delta):
                fields.append("mean_delay_s")
            for r in bootstrap(delta,fields):
                yield dict(regime=regime,comparison="C-"+ref,**r)


def main(src):
    start=time.monotonic()
    configure()
    require(digest(src/"plan.json")==read(src/"complete.json")["plan"],"Training")
    folder=Path(tempfile.mkdtemp(dir=RUN,prefix="validation15-"))
    print(folder,flush=True)
    check(folder)
    lookup={(r["arm"],r["seed"],r["light"]):r for r in read_rows(src/"snapshots.csv")
            if r["update"]==750}
    cases=read(VALID/"design.json")["cases"]
    refs={}
    rows=[]
    for x in read_rows(DATA/"traffic.csv"):
        if x["seed"]:
            continue
        if x["method"]=="fixed30":
            refs[x["trace"]]=x["folder"]
        rows.append({k:v for k,v in x.items() if k not in ("light","phase")})
    require(len(rows)==48 and len(refs)==12 and len(lookup)==30,"Coverage")
    with ProcessPoolExecutor(5,initializer=configure) as pool:
        jobs=[pool.submit(group,folder,src,arm,s,lookup,cases,refs) for s in SEEDS for arm in ARMS]
        for job in jobs:
            rows.extend(job.result())
    require(len(rows)==228,"Grid")
    export(folder/"traffic.csv",rows)
    export(folder/"service.csv",list(service(rows)))
    export(folder/"baselines.csv",list(service_deltas(rows)))
    export(folder/"contrasts.csv",list(contrasts(rows)))
    save(folder/"audit.json",dict(seconds=time.monotonic()-start,source=digest(src/"plan.json"),
                                  code=digest(Path(__file__)),baseline=digest(DATA/"traffic.csv")))
    print("Verified",folder)


if __name__=="__main__":
    main(Path(sys.argv[1]))
