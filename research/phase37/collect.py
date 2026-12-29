"""Prospective online duration comparison."""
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

TRACES = range(1500,1580)
ARMS = (0,5,10,15)


def regime(t):
    return "surge" if t<1560 else "directional" if t<1572 else "light"


def decision(action,elapsed,d):
    require(d in ARMS,"Duration")
    return int(elapsed==d) if 0<=elapsed<=d else action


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
        if not self.trigger and age==30 and action==1:
            score = cal.score(self.layout,j,phase,{k:q[k] for k in self.lanes})
            if score>=self.threshold:
                self.trigger = dict(t=self.t,light=j,phase=phase,score=score,state=list(state),
                    snapshot=prior.snapshot(self.conn,self.out/"before.xml"))
        if self.trigger and self.trigger["light"]==j:
            action = decision(action,self.t-self.trigger["t"],self.label)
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
    if trial.trigger:
        obj["hashes"]["before.xml"] = digest(path/"before.xml")
    save(dest/f"{trace}-{arm}.json",obj)
    return obj


def main():
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase37-"))
    print(dest,flush=True)
    save(dest/"protocol.json",dict(base="376943a",code=digest(Path(__file__)),arms=ARMS,
        threshold=34,logic=digest(Path(cal.__file__)),split="train",traces=list(TRACES),seed_offset=10000,
        regimes=[regime(t) for t in TRACES],
        continuation="Phase 31 prelude, 15A seed 11 update 750",
        action="first baseline switch at age 30 with score >=34, full episode, then resume",
        secondary="entry wait including unentered through 6000, common completion delay and worst origin",
        primary="all traces: incomplete runs and mean scheduled-to-exit time censored at 6000",
        workers=5))
    prior.check(dest)
    cases = []
    for t in TRACES:
        route,h = generate(dest,regime(t),t,"train")
        for arm in ARMS:
            cases.append(dict(trace=t,seed=t+10000,route=route.name,sha=h,arm=arm,threshold=34,regime=regime(t)))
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
