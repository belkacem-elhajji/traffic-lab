"""Prospective passive warning study on fresh surge demand."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
import tempfile
import time
from research.phase24 import collect as prior
from research.phase26.collect import Monitor
from research.reporting.phase5 import require
from research.baseline import ROOT,digest
from research.evaluate import evaluate,save
from research.demand import generate
from research.train import LIMIT,Pair,weights,timeout_only
from research.signals import LIGHTS

THRESHOLDS = (80,18,10,30,10)
TRACES = range(1600,1660)


def warning(phase,age,q,down,gap,one,two):
    return phase==2 and age==30 and all(x>=k for x,k in zip((q,down,gap,one,two),THRESHOLDS))


class Passive(prior.Branch):
    def start(self,c,out,groups):
        super().start(c,out,groups)
        self.sensor = Monitor.__new__(Monitor)
        self.sensor.start(c,out,groups)
        self.alerts = []

    def after_step(self,t,queues,r):
        super().after_step(t,queues,r)
        self.sensor.after_step(t,queues,r)

    def act(self,j,clock,queues,counts,request):
        if j=="J1" and clock.phase==2 and clock.age==30:
            row = self.sensor.rows[-1]
            require(row["t"]==self.t and clock.legal()==("hold","switch"),"Alignment")
            q = sum(queues[k] for k in ("-E1_0","E0_0","-E2_0","-E3_0"))
            if warning(clock.phase,clock.age,q,queues["E1_0"],row["gap"],row["first"],row["second"]):
                self.alerts.append(self.t)
        return super().act(j,clock,queues,counts,request)

    def finish(self):
        self.sensor.finish()
        return dict(super().finish(),alerts=self.alerts)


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
        ("manifest.json","signals.csv","queues.csv","trips.xml","monitor.csv","choices.json")})
    save(dest/f"{trace}.json",obj)
    return obj


def main():
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase27-"))
    print(dest,flush=True)
    save(dest/"protocol.json",dict(base="7c0fd21",code=digest(Path(__file__)),thresholds=THRESHOLDS,
        phase=2,age=30,split="train",traces=list(TRACES),seed_offset=10000,
        continuation="15A seed 11 update 750 after J1 HOLD, alternating search from 650/400",
        event="unfinished plus final 300s without arrivals or J1 exits and >=2 persistent internal vehicles",
        onset="first continuous occupancy of all persistent final J1 lane and vehicle pairs",
        early="strictly before onset, prior 60 seconds for timely detection",
        false="any alarm in a cleared run",benchmark=.05,workers=5))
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
