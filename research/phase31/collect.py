"""Prospective passive warning study on fresh surge demand."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
import tempfile
import time
from research.phase24 import collect as prior
from research.phase28.dev import Dual
from research.phase31 import calibrate as cal
from research.phase28 import core
from research.reporting.phase5 import require
from research.baseline import ROOT,digest
from research.evaluate import evaluate,save
from research.demand import generate
from research.train import LIMIT,Pair,weights,timeout_only
from research.signals import LIGHTS

TRACES = range(1800,1860)


ARMS = ("original","warning","traffic")


def eligible(t,age,action,prior_trigger):
    return not prior_trigger and age==30 and action==1 and t<=cal.END


class Policy(Dual,prior.Branch):
    def start(self,c,out,groups):
        super().start(c,out,groups)
        self.trigger = None
        self.layout = groups
        self.lanes = {k for g in groups.values() for k in g}
        self.geo = {j:core.geometry(out/"network2.net.xml",j) for j in LIGHTS}

    def act(self,j,clock,queues,counts,request):
        self.current = (clock.phase,clock.age,queues)
        return super().act(j,clock,queues,counts,request)

    def choose(self,j,state,request):
        action = super().choose(j,state,request)
        phase,age,q = self.current
        if self.label!="original" and eligible(self.t,age,action,self.trigger):
            if self.label=="traffic":
                fire = cal.score(self.layout,j,phase,{k:q[k] for k in self.lanes})>=self.threshold
            else:
                sensor = self.sensors[j]
                require(sensor.t==self.t,"Timing")
                fire = cal.alert(dict(gap=sensor.gap,dwell={k+"="+v:n for (k,v),n in sensor.dwell.items()}),self.geo[j])
            if fire:
                self.trigger = dict(t=self.t,light=j,phase=phase)
        if self.trigger and self.trigger["light"]==j and self.t<self.trigger["t"]+30:
            action = 0
            if self.future[j] and self.future[j][-1][0]==self.t:
                self.future[j][-1] = (self.t,state,action)
        return action

    def finish(self):
        return dict(super().finish(),trigger=self.trigger)


def run(dest,case):
    trace = case["trace"]
    route = dest/case["route"]
    require(trace in TRACES and digest(route)==case["sha"],"Demand")
    p = Pair(11)
    p.agents = {j:prior.bank["15A",11,j] for j in LIGHTS}
    p.initial = {j:weights(a) for j,a in p.agents.items()}
    trial = Policy(route,p,"validation",0,250)
    arm = case["arm"]
    trial.policy_name = f"{arm}-{trace}"
    trial.threshold = case["threshold"]
    trial.spec = prior.target(2+3*(trace%2),"J1")
    trial.forced,trial.label = 0,arm
    r = evaluate(dest,route,case["seed"],trial.policy_name,LIMIT,trial)
    path = dest/r["folder"]
    require(r["status"]=="ok" or timeout_only(r),str(r.get("error")))
    require(not r["adapter"]["training"] and not r["teleports"] and not r["collision_samples"],"Safety")
    for j in LIGHTS:
        a = r["adapter"][j]
        require(a["before"]==a["after"]==p.initial[j] and a["epsilon_end"]==a["random_actions"]==0,"Frozen")
    obj = dict(**case,folder=r["folder"],hashes={f:digest(path/f) for f in
        ("manifest.json","signals.csv","queues.csv","trips.xml","J1/monitor.csv","J2/monitor.csv","choices.json")})
    save(dest/f"{trace}-{arm}.json",obj)
    return obj


def main():
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase31-"))
    print(dest,flush=True)
    calibration = cal.calibrate()
    require(calibration==dict(threshold=34,warning=40,traffic=40,n=60),"Calibration")
    save(dest/"protocol.json",dict(base="d157fb8",code=digest(Path(__file__)),arms=ARMS,
        calibration=calibration,logic=digest(Path(cal.__file__)),conflicts=digest(Path(core.__file__)),
        split="train",traces=list(TRACES),seed_offset=10000,
        continuation="15A seed 11 update 750 after J1 HOLD, alternating search from 650/400",
        action="one 30s extension at first qualifying baseline switch at age 30 through t=2100",
        frequency="absolute difference up to 10 percentage points, fixed before observation",
        primary="all traces: incomplete runs and mean scheduled-to-exit time censored at 6000",
        workers=5))
    prior.check(dest)
    cases = []
    for t in TRACES:
        route,h = generate(dest,"surge",t,"train")
        for arm in ARMS:
            cases.append(dict(trace=t,seed=t+10000,route=route.name,sha=h,arm=arm,threshold=calibration["threshold"]))
    require(len({x["sha"] for x in cases})==len(TRACES),"Duplicate")
    save(dest/"design.json",cases)
    with ProcessPoolExecutor(5,initializer=prior.setup) as pool:
        jobs = [pool.submit(run,dest,c) for c in cases]
        rows = []
        for f in as_completed(jobs):
            rows.append(f.result())
            if len(rows)%10==0:
                print(len(rows),round(time.monotonic()-start,1),flush=True)
    save(dest/"results.json",sorted(rows,key=lambda x:(x["trace"],x["arm"])))
    save(dest/"complete.json",dict(seconds=time.monotonic()-start,
        hashes={f:digest(dest/f) for f in ("design.json","protocol.json","results.json")}))


if __name__=="__main__":
    main()
