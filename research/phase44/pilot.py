"""Frozen J1 cross-street correction on matched validation traffic."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
import tempfile
import time
from research.phase42 import pilot as prior
from research.phase42.pilot import (ROOT,OLD,read,save,digest,require,weights,SEEDS,setup,
    a,verify,load,timeout_only,check,evaluate,LIMIT,generate,Request)
from research.demand import REGIMES

TRACES = tuple(range(2800,2824))
LEARNED = ("B","target","guard")
RULES = ("fixed30","scripted","actuated","pressure")
ARMS = [(k,s) for k in LEARNED for s in SEEDS]+[(k,0) for k in RULES]


def eligible(history,t,last):
    if t<120 or t-last<120:
        return False
    recent = history[-120:]
    return (len(recent)==120 and sum(q["E0_0"] for q in recent)>=1440 and
            all(recent[-1][lane]==0 and sum(q[lane] for q in recent)<=600
                for lane in ("-E2_0","-E3_0")))


class Trial(prior.Committed):
    skip = None
    last = -120

    def act(self,j,clock,q,n,request):
        req = super().act(j,clock,q,n,request)
        if j=="J1" and clock.age==30 and clock.phase==0 and self.kind in ("target","guard"):
            e = self.active[j]
            if e["index"] and e["pressure_index"]==0 and self.t!=self.skip:
                if self.kind=="target" or eligible(self.qhistory,self.t,self.last):
                    e["index"] = 0
                    self.last = self.t
                    return Request.SWITCH
        return req


def run(dest,c,k,s):
    route = dest/c["route"]
    require(c["trace"] in TRACES and digest(route)==c["sha"],"Demand")
    name = k+str(s) if s else k
    adapter = None
    if k in LEARNED:
        adapter = Trial(name,prior.bank[s],route,0)
        adapter.kind = k
    elif k=="fixed30":
        adapter = a.Fixed()
    r = evaluate(dest,route,c["trace"]+10000,name,LIMIT,adapter)
    require(r["status"]=="ok" or timeout_only(r),str(r.get("error")))
    path = dest/r["folder"]
    files = ["manifest.json","signals.csv","queues.csv","trips.xml"]
    if k in LEARNED:
        files.append("decisions.json")
        v = r["adapter"]
        require(v["epsilon"]==v["random"]==0 and v["updates"]==0 and
                v["weights"]==weights(prior.bank[s]),"Frozen")
        verify(load(path/"signals.csv"),read(path/"decisions.json"),r["end_s"])
    obj = dict(**c,arm=k,model=s,folder=r["folder"],hashes={f:digest(path/f) for f in files})
    save(dest/f"{name}-{c['trace']}.json",obj)
    return obj


def main():
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase44-"))
    print(dest,flush=True)
    require(digest(OLD/"complete.json")==read(ROOT/"results/phase41/audit.json")["source"],"Archive")
    done = read(OLD/"complete.json")
    for f,h in done["hashes"].items():
        require(digest(OLD/f)==h,"Provenance")
    plan = read(OLD/"plan.json")
    require(plan["code"]["agent.py"]==digest(Path(a.__file__)) and read(OLD/"B/plan.json")==plan,"Architecture")
    cases = []
    for i,t in enumerate(TRACES):
        regime = REGIMES[i%3]
        route,h = generate(dest,regime,t,"validation")
        cases.append(dict(trace=t,route=route.name,sha=h,panel=regime))
    require(len(set(x["sha"] for x in cases))==len(cases),"Duplicates")
    save(dest/"plan.json",dict(base="e0f4a1b",code=digest(Path(__file__)),parent=digest(Path(prior.__file__)),
        cases=cases,arms=ARMS,source=digest(OLD/"complete.json"),workers=5,split="validation",seed_offset=10000,
        primary="guard minus B per regime, failures then paired mean delay on shared completions",
        target="J1 phase 0 age 30 only, switch if phase 2 pressure strictly higher",
        guard="target only with last 120s E0 mean >=12, each J1 side mean <=5 and zero halted now, >=120s between cancellations",
        fairness="E2 and E3 separately, no increase in mean or p95 trip delay or unfinished counts. Report entry and completion. No assumed acceptable penalty.",
        reference="Phase 43 target, fixed30, fixed42, actuated and pressure"))
    check(dest)
    rows = []
    with ProcessPoolExecutor(5,initializer=setup) as pool:
        jobs = [pool.submit(run,dest,c,k,s) for c in cases for k,s in ARMS]
        for f in as_completed(jobs):
            rows.append(f.result())
            if len(rows)%19==0:
                print(len(rows),round(time.monotonic()-start,1),flush=True)
    save(dest/"results.json",sorted(rows,key=lambda x:(x["trace"],x["arm"],x["model"])))
    save(dest/"complete.json",dict(seconds=time.monotonic()-start,
        hashes={f:digest(dest/f) for f in ("plan.json","results.json","gate.json")}))


if __name__=="__main__":
    main()
