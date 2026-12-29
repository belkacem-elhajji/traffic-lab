"""One-decision interventions with a shared max-pressure continuation."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import tempfile
import time

from research.baseline import ROOT,digest
from research.demand import REGIMES,generate
from research.evaluate import evaluate,save
from research.gate import check
from research.phase6.pilot import configure,Trial
from research.phase7.branches import prefix
from research.phase12.pilot import eligible
from research.phase13.replay import inputs,RUN
from research.reporting.phase5 import read,require
from research.signals import Request,policy
from research.train import LIMIT,Pair,timeout_only
from research.verify_replay import verify_intervals


def design(i):
    require(0<=i<12,"Validation only")
    targets=[]
    for k in range(4):
        targets.append(dict(light=("J1","J2")[k//2],phase=2*(k%2),
                            start=(400,600,800,1000)[(k+i//3)%4]))
    return dict(trace=2140+i,seed=12140+i,regime=REGIMES[i%3],targets=targets)


class PressureProbe(Trial):
    def init_agents(self):
        super().init_agents()
        self.t=0
        self.found={}

    def act(self,j,clock,queues,counts,request):
        choice=policy("pressure",clock,j,self.groups,queues,counts)
        return super().act(j,clock,queues,counts,choice)

    def choose(self,j,state,request):
        self.calls[j]+=1
        a=int(request==Request.SWITCH)
        for k,c in enumerate(self.case["targets"]):
            if k not in self.found and eligible(c,self.t,j,state):
                self.found[k]=dict(t=self.t,idx=len(self.samples[j]),pressure=a)
                if self.flip==k:
                    return 1-a
        return a

    def after_step(self,t,queues,r):
        super().after_step(t,queues,r)
        self.t=t+1

    def finish(self):
        require(len(self.found)==4,"Missing decisions")
        return dict(super().finish(),anchors=self.found)


def run(folder,c):
    route=folder/c["route"]
    require(digest(route)==c["sha"],"Demand")
    pairs=[]
    for k in range(-1,4):
        # The validation adapter logs raw intervals. No learner selects an action.
        trial=PressureProbe(route,Pair(11),"validation",0,250)
        trial.case,trial.flip=c,k
        trial.policy_name="maxpressure" if k<0 else f"opposite{k}"
        r=evaluate(folder,route,c["seed"],trial.policy_name,LIMIT,trial)
        require(r["status"]=="ok" or timeout_only(r),"Unexpected failure")
        path=folder/r["folder"]
        if r["status"]=="ok":
            verify_intervals(path,r)
        if k<0:
            original,base=r,path
            continue
        for field in ("scheduled","inputs","config","code","arguments","sumo","python","seed"):
            require(original[field]==r[field],"Unpaired "+field)
        anchor=original["adapter"]["anchors"][k]
        require(anchor==r["adapter"]["anchors"][k],"Anchor")
        for name,n in (("signals.csv",2*anchor["t"]),("queues.csv",anchor["t"])):
            require(prefix(base/name,n)==prefix(path/name,n),"History")
        j=c["targets"][k]["light"]
        a,b=[read(f/(j+"-intervals.json"))[anchor["idx"]] for f in (base,path)]
        require(a["state"]==b["state"] and a["action"]==anchor["pressure"]==1-b["action"]
                and sorted([a["seconds"],b["seconds"]])==[1,33],"Branches")
        hold,switch=(path,base) if anchor["pressure"] else (base,path)
        pairs.append(dict(trace=c["trace"],regime=c["regime"],**c["targets"][k],**anchor,
                          hold=hold.name,switch=switch.name))
    return pairs


def main():
    start=time.monotonic()
    configure()
    folder=Path(tempfile.mkdtemp(dir=RUN,prefix="phase16-"))
    print(folder,flush=True)
    inputs()
    check(folder)
    cases=[design(i) for i in range(12)]
    for c in cases:
        route,sha=generate(folder,c["regime"],c["trace"],"validation")
        c.update(route=route.name,sha=sha)
    save(folder/"design.json",dict(cases=cases,code=digest(Path(__file__)),
         primary="lower whole-run delay, paired under pressure continuation",
         support="same seed, light, age and phase, L1 distances in vehicle counts 0, 4 and 12"))
    with ProcessPoolExecutor(5,initializer=configure) as pool:
        pairs=[row for block in pool.map(run,[folder]*12,cases) for row in block]
    require(len(pairs)==48,"Pairs")
    save(folder/"pairs.json",pairs)
    save(folder/"complete.json",dict(seconds=time.monotonic()-start,design=digest(folder/"design.json")))
    print("Completed",folder)


if __name__=="__main__":
    main()
