"""Matched one-time timing changes followed by the same frozen controller."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
import tempfile
import time
from research.phase24 import collect as prior
from research.phase25.audit import load
from research.phase7.branches import prefix
from research.reporting.phase5 import require,read
from research.baseline import ROOT,digest
from research.evaluate import evaluate,save
from research.train import LIMIT,Pair,weights,timeout_only
from research.signals import LIGHTS

SRC = ROOT/"runs/phase28-wfmdief6"
PANEL = ROOT/"results/phase28/fresh"
ARMS = ("extend","early","coordinate")


def timetable(ages,j,arm):
    require(set(ages)==set(LIGHTS) and all(0<=a<=60 for a in ages.values())
            and 30<=ages[j]<60,"Invalid ages")
    earliest = {k:max(0,30-a) for k,a in ages.items()}
    if arm=="extend":
        plan = {j:60-ages[j]}
    elif arm=="early":
        plan = earliest
    elif arm=="coordinate":
        plan = dict.fromkeys(ages,max(earliest.values()))
    else:
        raise ValueError(arm)
    require(all(30<=ages[k]+v<=60 for k,v in plan.items()),"No common window")
    return plan


class Intervention(prior.Branch):
    def choose(self,j,state,request):
        original = super().choose(j,state,request)
        if j in self.ends and self.trigger<=self.t<=self.ends[j]:
            action = int(self.t==self.ends[j])
            self.overrides.append([self.t,j,original,action])
            if self.future[j] and self.future[j][-1][0]==self.t:
                self.future[j][-1] = (self.t,state,action)
            return action
        return original

    def finish(self):
        return dict(super().finish(),overrides=self.overrides,ends=self.ends,trigger=self.trigger)


def design():
    require(digest(SRC/"results.json")==read(SRC/"complete.json")["hashes"]["results.json"],"Source")
    first = {}
    for x in load(PANEL/"lights.csv"):
        if x["rule"]=="persistent" and x["mode"]=="legal" and x["first"]:
            t = int(x["trace"])
            first[t] = min(first.get(t,(99999,)),(int(x["first"]),x["light"]))
    cases = []
    for obj in read(SRC/"results.json"):
        trace = obj["trace"]
        if trace not in first:
            continue
        base = SRC/obj["folder"]
        require(all(digest(base/f)==h for f,h in obj["hashes"].items()),"Hash")
        sig = load(base/"signals.csv")
        targets = [("first",*first[trace])]
        if trace in (1739,1758):
            targets.append(("late",{1739:1086,1758:1350}[trace],"J2"))
        for panel,t,j in targets:
            now = sig[2*t:2*t+2]
            require(all(int(x["previous"]) in (0,2) and int(x["t"])==t for x in now),"Green")
            ages = {x["light"]:int(x["age_before"]) for x in now}
            for arm in ARMS:
                ends = {k:t+v for k,v in timetable(ages,j,arm).items()}
                cases.append(dict(panel=panel,trace=trace,light=j,t=t,arm=arm,ends=ends,
                    base=base.name,route=obj["route"],sha=obj["sha"]))
    require(len(first)==42 and {1709,1739,1758}<=first.keys(),"Panel")
    return cases


def run(dest,case):
    trace = case["trace"]
    base = SRC/case["base"]
    route = base/case["route"]
    require(1700<=trace<1760 and digest(route)==case["sha"],"Demand")
    p = Pair(11)
    p.agents = {j:prior.bank["15A",11,j] for j in LIGHTS}
    p.initial = {j:weights(a) for j,a in p.agents.items()}
    trial = Intervention(route,p,"validation",0,250)
    key = f'{trace}-{case["panel"]}-{case["arm"]}'
    trial.policy_name = key
    trial.spec = prior.target(2+3*(trace%2),"J1")
    trial.forced,trial.label = 0,"reference"
    trial.ends,trial.trigger,trial.overrides = case["ends"],case["t"],[]
    r = evaluate(dest,route,10000+trace,key,LIMIT,trial)
    path = dest/r["folder"]
    require(r["status"]=="ok" or timeout_only(r),str(r.get("error")))
    old = read(base/"manifest.json")
    for k in ("inputs","seed","scheduled","arguments","config","sumo","python"):
        require(r[k]==old[k],k)
    require(not r["adapter"]["training"] and not r["teleports"] and not r["collision_samples"],"Safety")
    for j in LIGHTS:
        a = r["adapter"][j]
        require(a["before"]==a["after"]==p.initial[j]==old["adapter"][j]["before"]
                and a["epsilon_end"]==a["random_actions"]==0,"Frozen")
    for name,n in (("signals.csv",2*case["t"]),("queues.csv",case["t"])):
        require(prefix(base/name,n)==prefix(path/name,n),"Prehistory")
    obj = dict(**case,folder=r["folder"],hashes={f:digest(path/f) for f in
        ("manifest.json","signals.csv","queues.csv","trips.xml","choices.json")})
    save(dest/f"{key}.json",obj)
    return obj


def main():
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase29-"))
    print(dest,flush=True)
    cases = design()
    save(dest/"design.json",dict(cases=cases,code=digest(Path(__file__)),base="832cad4",
        workers=5,primary="first legal persistent warning at either light, once per run",
        secondary="later J2 warnings selected retrospectively on failures only"))
    prior.check(dest)
    with ProcessPoolExecutor(5,initializer=prior.setup) as pool:
        jobs = [pool.submit(run,dest,c) for c in cases]
        rows = []
        for f in as_completed(jobs):
            rows.append(f.result())
            if len(rows)%15==0:
                print(len(rows),round(time.monotonic()-start,1),flush=True)
    save(dest/"results.json",sorted(rows,key=lambda x:(x["trace"],x["panel"],x["arm"])))
    save(dest/"complete.json",dict(seconds=time.monotonic()-start,
        hashes={f:digest(dest/f) for f in ("design.json","results.json")}))


if __name__=="__main__":
    main()
