"""Fresh, training-only two-action interventions, followed by frozen greedy control."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
import tempfile
import time
from research.baseline import digest
from research.demand import generate
from research.evaluate import evaluate,save
from research.gate import check
from research.phase6.pilot import Trial,configure
from research.phase7.branches import prefix
from research.phase16.core import features
from research.phase18.pilot import snapshot
from research.phase19.audit import models,RUN
from research.reporting.phase5 import require
from research.signals import LIGHTS
from research.train import LIMIT,Pair,weights,timeout_only
from research.verify_replay import verify_intervals

ARM,SEED = "15A",11


def setup():
    global bank
    configure()
    bank = models()


def target(i,j):
    require(0<=i<80 and j in LIGHTS,"Training grid")
    k = i//2
    b = int(j=="J2")
    return dict(light=j,phase=2*((k//4+b)%2),age=(30,35,45,55)[(k+2*b)%4],
                start=400+300*((k//8+b)%2))


def eligible(t,s,spec):
    return (t>=spec["start"] and t<1400 and
            (t>=1100 or s[12+spec["phase"]//2]==1) and
            30+round(s[-1]*30)==spec["age"] and sum(features(s)[::3])>=10)


class Branch(Trial):
    def start(self,c,out,groups):
        self.conn = c
        self.t = 0
        self.anchor = None
        self.future = {j:[] for j in LIGHTS}
        super().start(c,out,groups)

    def after_step(self,t,queues,r):
        super().after_step(t,queues,r)
        self.t = t+1

    def choose(self,j,state,request):
        self.calls[j] += 1
        if not self.anchor and j==self.spec["light"]:
            if eligible(self.t,state,self.spec):
                self.anchor = dict(t=self.t,idx=len(self.samples[j]),phase=0 if state[12] else 2,
                    age=30+round(state[-1]*30),state=list(state),stopped=sum(features(state)[::3]),
                    snapshot=snapshot(self.conn,self.out/"anchor.xml"))
                return self.forced
            # A fixed pre-intervention clock supplies later ages even if the
            # greedy policy would always switch at its first opportunity.
            return int(30+round(state[-1]*30)>=self.spec["age"])
        action = self.agents[j].choose(state)
        if self.anchor and self.t>self.anchor["t"]:
            self.future[j].append((self.t,state,action))
        return action

    def finish(self):
        save(self.out/"choices.json",self.future)
        return dict(Trial.finish(self),anchor=self.anchor,spec=self.spec,forced=self.forced,arm=ARM)


def task(dest,c,j):
    route = dest/c["route"]
    require(c["split"]=="train" and 1300<=c["trace"]<1380 and digest(route)==c["sha"],"Demand")
    spec = target(c["trace"]-1300,j)
    key = f'{c["trace"]}-{j}'
    history = []
    for act in (0,1):
        p = Pair(SEED)
        p.agents = {k:bank[ARM,SEED,k] for k in LIGHTS}
        p.initial = {k:weights(a) for k,a in p.agents.items()}
        trial = Branch(route,p,"validation",0,250)
        trial.policy_name = f"train23-{key}-{act}"
        trial.spec,trial.forced = spec,act
        r = evaluate(dest,route,c["seed"],trial.policy_name,LIMIT,trial)
        path = dest/r["folder"]
        require(r["status"]=="ok" or timeout_only(r),"Unexpected failure")
        if not r["unfinished"]:
            verify_intervals(path,r)
        for k in LIGHTS:
            a = r["adapter"][k]
            require(a["before"]==a["after"]==p.initial[k] and a["epsilon_end"]==a["random_actions"]==0,
                    "Policy drift")
        history.append(dict(folder=path.name,hashes={f:digest(path/f) for f in
             ("manifest.json","signals.csv","queues.csv","trips.xml","choices.json",
              "J1-intervals.json","J2-intervals.json")}))
        if not act:
            base,left,x = r,path,trial.anchor
            if x is None:
                break
        else:
            require(trial.anchor==x,"SUMO snapshot or anchor")
            for field in ("scheduled","inputs","config","code","arguments","sumo","python","seed"):
                require(base[field]==r[field],"Unpaired "+field)
            for name,n in (("signals.csv",2*x["t"]),("queues.csv",x["t"])):
                require(prefix(left/name,n)==prefix(path/name,n),"Prehistory")
    item = dict(key=key,trace=c["trace"],regime=c["regime"],spec=spec,anchor=x,history=history)
    save(dest/(key+".json"),item)
    return item


def main():
    start = time.monotonic()
    configure()
    dest = Path(tempfile.mkdtemp(dir=RUN,prefix="phase23-"))
    print(dest,flush=True)
    check(dest)
    cases = []
    for i in range(80):
        regime = ("directional","surge")[i%2]
        route,sha = generate(dest,regime,1300+i,"train")
        cases.append(dict(trace=1300+i,seed=11300+i,regime=regime,split="train",route=route.name,sha=sha))
    save(dest/"design.json",dict(cases=cases,arm=ARM,seed=SEED,update=750,base="b8f0a44",
        code=digest(Path(__file__)),workers=5,rule="first >=10 stopped at scheduled age and phase, either phase from 1100 to 1399",
        selection="force both actions, other junction greedy throughout, both greedy after intervention"))
    results = []
    with ProcessPoolExecutor(5,initializer=setup) as pool:
        jobs = [pool.submit(task,dest,c,j) for c in cases for j in LIGHTS]
        for f in as_completed(jobs):
            results.append(f.result())
            if len(results)%20==0:
                print("Verified",len(results),round(time.monotonic()-start,1),flush=True)
    save(dest/"results.json",sorted(results,key=lambda x:x["key"]))
    save(dest/"complete.json",dict(seconds=time.monotonic()-start,design=digest(dest/"design.json"),
                                  results=digest(dest/"results.json")))


if __name__=="__main__":
    main()
