"""Frozen J1 cross-street correction on matched validation traffic."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
import tempfile
import time
from research.phase42 import pilot as prior
from research.phase42.pilot import (ROOT,OLD,read,save,digest,require,weights,SEEDS,setup,
    a,verify,load,timeout_only,check,evaluate,LIMIT,generate,Request)
from research.demand import REGIMES

TRACES = tuple(range(2700,2724))
LEARNED = ("B","target","replaceJ1")
RULES = ("fixed30","scripted","actuated","pressure")
ARMS = [(k,s) for k in LEARNED for s in SEEDS]+[(k,0) for k in RULES]


def correct(j,h,gap,index):
    # Quantize to thirds to preserve exact pressure ties.
    return 0 if j=="J1" and h==0 and round(gap*3)<0 else index


class Trial(prior.Committed):
    def act(self,j,clock,q,n,request):
        req = super().act(j,clock,q,n,request)
        if self.kind=="target" and clock.age==30 and clock.phase%2==0:
            e = self.active[j]
            e["index"] = correct(j,clock.phase,40*e["state"][16],e["model_index"])
            return Request.HOLD if e["index"] else Request.SWITCH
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
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase43-"))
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
    save(dest/"plan.json",dict(base="d6875a0",code=digest(Path(__file__)),parent=digest(Path(prior.__file__)),
        cases=cases,arms=ARMS,source=digest(OLD/"complete.json"),workers=5,split="validation",seed_offset=10000,
        primary="target minus B per regime, failures then paired mean delay on shared completions",
        target="J1 phase 0 age 30 only, switch if phase 2 pressure strictly higher",
        fairness="E2 and E3 separately, no increase in mean or p95 trip delay or unfinished counts. Report entry and completion. No assumed acceptable penalty.",
        reference="full graded J1 replacement, fixed30, fixed42, actuated and pressure"))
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
