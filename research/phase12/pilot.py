"""Frozen own-policy counterfactuals on new validation traffic only."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import tempfile
import time

from research.baseline import ROOT,digest
from research.demand import REGIMES,generate
from research.evaluate import evaluate,save
from research.gate import check
from research.phase6.pilot import Trial,configure,PERIODS
from research.phase7.branches import prefix
from research.phase8.minimum import Minimum
from research.phase11.pilot import MODELS,SEEDS,RUN
from research.reporting.phase5 import read,require
from research.train import Pair,BASELINES,LIMIT,timeout_only
from research.verify_replay import verify_intervals

WORKERS=6


def design():
    for k in range(12):
        # Four junction/phase combinations within each regime.
        rep=k//3
        yield dict(trace=2120+k,regime=REGIMES[k%3],light=("J1","J2")[rep//2],
                   phase=2*(rep%2),start=(450,750,750,450)[rep],seed=12120+k)


def eligible(c,t,j,state):
    return j==c["light"] and t>=c["start"] and state[12+c["phase"]//2]==1 and state[14]==0


class Probe(Trial):
    def init_agents(self):
        super().init_agents()
        self.t=0
        self.change=None

    def choose(self,j,state,request):
        greedy=super().choose(j,state,request)
        if self.change is None and eligible(self.case,self.t,j,state):
            self.change=dict(t=self.t,idx=len(self.samples[j]),greedy=greedy)
            return self.action
        return greedy

    def after_step(self,t,queues,r):
        super().after_step(t,queues,r)
        self.t=t+1

    def finish(self):
        require(self.change is not None,"No intervention")
        return dict(super().finish(),change=self.change)


def verify_pair(dest,case,h,s):
    x=h["adapter"]["change"]
    require(x==s["adapter"]["change"],"Different decisions")
    paths=[dest/r["folder"] for r in (h,s)]
    for name,n in (("signals.csv",2*x["t"]),("queues.csv",x["t"])):
        require(prefix(paths[0]/name,n)==prefix(paths[1]/name,n),"History")
    a,b=[read(p/(case["light"]+"-intervals.json"))[x["idx"]] for p in paths]
    require(a["state"]==b["state"] and (a["action"],b["action"])==(0,1)
            and (a["seconds"],b["seconds"])==(1,33),"Branch mismatch")


def simulate(dest,c,name,adapter=None):
    route=dest/c["route"]
    require(digest(route)==c["sha"],"Demand")
    r=evaluate(dest,route,c["seed"],name,LIMIT,adapter)
    require(r["status"]=="ok" or timeout_only(r),r.get("error","Simulation failure"))
    if isinstance(adapter,Probe) and r["status"]=="ok":
        verify_intervals(dest/r["folder"],r)
    return r


def group(dest,cases,label,sha):
    if isinstance(label,str):
        for c in cases:
            simulate(dest,c,label,Minimum() if label=="fixed30" else None)
        return
    version,p,s=label
    folder=MODELS[version]
    file=folder/str(p)/f"seed-{s}-ep-30.pt"
    require(digest(file)==sha,"Checkpoint")
    pair,ep=Pair.restore(file,digest(folder/"plan.json"))
    require(ep==30 and pair.seed==s,"Checkpoint label")
    for a in pair.agents.values():
        require(a.updates==2250,"Update count")
        a.online.requires_grad_(False)
    for c in cases:
        results=[]
        for action in (0,1):
            trial=Probe(dest/c["route"],pair,"validation",0,p)
            trial.case,trial.action=c,action
            trial.policy_name=f"own-{version}-{p}-{s}-{action}"
            results.append(simulate(dest,c,trial.policy_name,trial))
        verify_pair(dest,c,*results)


def main():
    configure()
    start=time.monotonic()
    dest=Path(tempfile.mkdtemp(dir=RUN,prefix="phase12-"))
    print(dest,flush=True)
    for k,m in read(ROOT/"legacy/manifest.json").items():
        require(digest(Path.home()/k)==m["sha256"],"Legacy")
    models=read(RUN/"phase11-zqvnvouq/audit.json")["models"]
    for folder in MODELS.values():
        require(digest(folder/"plan.json")==read(folder/"complete.json")["plan_hash"],"Plan")
        for file,sha in read(folder/"plan.json")["code"].items():
            require(digest(ROOT/"research"/file)==sha,"Code")
    cases=list(design())
    for c in cases:
        path,sha=generate(dest,c["regime"],c["trace"],"validation")
        c.update(route=path.name,sha=sha)
    jobs=[(v,p,s) for s in SEEDS for p in PERIODS for v in MODELS]
    save(dest/"design.json",dict(cases=cases,models=models,workers=WORKERS,driver=digest(Path(__file__)),
         endpoint="first free decision at or after 120 seconds",limit=LIMIT,
         criterion="paired tail and online gap through clearance, exclude censored from return scores"))
    check(dest)
    with ProcessPoolExecutor(WORKERS,initializer=configure) as pool:
        futures=[]
        for label in [*jobs,"fixed30",*BASELINES]:
            sha=None
            if isinstance(label,tuple):
                v,p,s=label
                sha=models[str((MODELS[v]/str(p)/f"seed-{s}-ep-30.pt").relative_to(RUN))]
            futures.append(pool.submit(group,dest,cases,label,sha))
        for f in futures:
            f.result()
    save(dest/"complete.json",dict(seconds=time.monotonic()-start,design=digest(dest/"design.json")))
    print("Completed",dest)


if __name__=="__main__":
    main()
