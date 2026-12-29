"""Prospective passive warning study on fresh surge demand."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
import tempfile
import time
from research.phase24 import collect as prior
from research.phase28.dev import Dual
from research.phase28 import core
from research.reporting.phase5 import require
from research.baseline import ROOT,digest
from research.evaluate import evaluate,save
from research.demand import generate
from research.train import LIMIT,Pair,weights,timeout_only
from research.signals import LIGHTS

TRACES = range(1700,1760)


class Passive(Dual,prior.Branch):
    pass


def run(dest,case):
    trace = case["trace"]
    route = dest/case["route"]
    require(trace in TRACES and digest(route)==case["sha"],"Demand")
    p = Pair(11)
    p.agents = {j:prior.bank["15A",11,j] for j in LIGHTS}
    p.initial = {j:weights(a) for j,a in p.agents.items()}
    trial = Passive(route,p,"validation",0,250)
    trial.policy_name = f"passive-{trace}"
    trial.spec = prior.target(2+3*(trace%2),"J1")
    trial.forced,trial.label = 0,"reference"
    r = evaluate(dest,route,case["seed"],trial.policy_name,LIMIT,trial)
    path = dest/r["folder"]
    require(r["status"]=="ok" or timeout_only(r),str(r.get("error")))
    require(not r["adapter"]["training"] and not r["teleports"] and not r["collision_samples"],"Safety")
    for j in LIGHTS:
        a = r["adapter"][j]
        require(a["before"]==a["after"]==p.initial[j] and a["epsilon_end"]==a["random_actions"]==0,"Frozen")
    obj = dict(**case,folder=r["folder"],hashes={f:digest(path/f) for f in
        ("manifest.json","signals.csv","queues.csv","trips.xml","J1/monitor.csv","J2/monitor.csv","choices.json")})
    save(dest/f"{trace}.json",obj)
    return obj


def main():
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase28-"))
    print(dest,flush=True)
    save(dest/"protocol.json",dict(base="ee436e7",code=digest(Path(__file__)),rules=core.RULES,
        primary="persistent",logic=digest(Path(core.__file__)),sensor=digest(Path(__file__).with_name("dev.py")),
        split="train",traces=list(TRACES),seed_offset=10000,
        continuation="15A seed 11 update 750 after J1 HOLD, alternating search from 650/400",
        event="unfinished plus final 300s without arrivals or local exits and >=2 persistent internal vehicles",
        onset="first continuous occupancy of all persistent final local lane and vehicle pairs",
        early="strictly before onset, prior 60 seconds for timely detection",
        false="any alarm at either light in a cleared run",benchmark=.05,workers=5))
    prior.check(dest)
    cases = []
    for t in TRACES:
        route,h = generate(dest,"surge",t,"train")
        cases.append(dict(trace=t,seed=t+10000,route=route.name,sha=h))
    require(len({x["sha"] for x in cases})==len(TRACES),"Duplicate")
    save(dest/"design.json",cases)
    with ProcessPoolExecutor(5,initializer=prior.setup) as pool:
        jobs = [pool.submit(run,dest,c) for c in cases]
        rows = []
        for f in as_completed(jobs):
            rows.append(f.result())
            if len(rows)%10==0:
                print(len(rows),round(time.monotonic()-start,1),flush=True)
    save(dest/"results.json",sorted(rows,key=lambda x:x["trace"]))
    save(dest/"complete.json",dict(seconds=time.monotonic()-start,
        hashes={f:digest(dest/f) for f in ("design.json","protocol.json","results.json")}))


if __name__=="__main__":
    main()
