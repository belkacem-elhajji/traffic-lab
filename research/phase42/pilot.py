"""Directional duration matching, cadence controls and single-junction replacements."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
import tempfile
import time
import shutil
from research.phase40.audit import (checkpoint,verify,ROOT,read,save,digest,require,configure,
    weights,timeout_only,SEEDS,trips,load,a)
from research.phase40.pilot import check,evaluate,LIMIT
from research.demand import generate
from research.signals import Request,policy

OLD = ROOT/"runs/phase41-_pi01e6r"
PRIOR = (2601,2604,2607,2610)
FRESH = tuple(range(2640,2652))
LEARNED = ("B","replaceJ1","replaceJ2")
COMMIT = ("graded","binary")
RULES = ("pressure","cap45","step5","fixed30","scripted","actuated")
ARMS = [(k,s) for k in LEARNED for s in SEEDS]+[(k,0) for k in COMMIT+RULES]


def seconds(gap,binary=False):
    # Pressure is quantized in thirds. A tie favors the existing green.
    thirds = round(3*gap)
    if thirds<0:
        return 0
    if binary:
        return 15
    return 5 if thirds<=7 else 10 if thirds<=15 else 15


class Committed(a.Policy):
    def act(self,j,clock,q,n,request):
        req = super().act(j,clock,q,n,request)
        if clock.phase%2 or clock.age<30:
            return req
        e = self.active[j]
        if clock.age==30:
            e["model_index"] = e["index"]
            e["pressure_index"] = a.ACTIONS.index(seconds(40*e["state"][16],self.kind=="binary"))
            if self.kind in COMMIT or self.kind=="replace"+j:
                e["index"] = e["pressure_index"]
        return Request.SWITCH if clock.age>=30+a.ACTIONS[e["index"]] else Request.HOLD


class Capped(a.Fixed):
    def start(self,c,out,groups):
        self.groups = groups

    def act(self,j,clock,q,n,request):
        if clock.phase%2 or clock.age<30:
            return Request.HOLD
        if clock.age>=45:
            return Request.SWITCH
        if self.policy_name=="step5" and clock.age%5:
            return Request.HOLD
        return policy("pressure",clock,j,self.groups,q,n)


def setup():
    global bank
    configure()
    bank = {s:checkpoint(OLD/"B",s,30,read(OLD/"B"/f"{s}-done.json")["snapshots"]) for s in SEEDS}


def run(dest,c,k,s):
    route = dest/c["route"]
    require(c["trace"] in PRIOR+FRESH and digest(route)==c["sha"],"Demand")
    name = k+str(s) if s else k
    adapter = None
    if k in LEARNED+COMMIT:
        # Standalone pressure runs log seed 11 as an unused shadow prediction.
        adapter = Committed(name,bank[s or 11],route,0)
        adapter.kind = k
    elif k in ("cap45","step5"):
        adapter = Capped()
        adapter.policy_name = name
    elif k=="fixed30":
        adapter = a.Fixed()
    r = evaluate(dest,route,c["trace"]+10000,name,LIMIT,adapter)
    require(r["status"]=="ok" or timeout_only(r),str(r.get("error")))
    path = dest/r["folder"]
    files = ["manifest.json","signals.csv","queues.csv","trips.xml"]
    if k in LEARNED+COMMIT:
        files.append("decisions.json")
        v = r["adapter"]
        require(v["epsilon"]==v["random"]==0 and v["updates"]==0 and
                v["weights"]==weights(bank[s or 11]),"Frozen")
        verify(load(path/"signals.csv"),read(path/"decisions.json"),r["end_s"])
    obj = dict(**c,arm=k,model=s,folder=r["folder"],hashes={f:digest(path/f) for f in files})
    save(dest/f"{name}-{c['trace']}.json",obj)
    return obj


def main():
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase42-"))
    print(dest,flush=True)
    require(digest(OLD/"complete.json")==read(ROOT/"results/phase41/audit.json")["source"],"Archive")
    done = read(OLD/"complete.json")
    for f,h in done["hashes"].items():
        require(digest(OLD/f)==h,"Provenance")
    plan = read(OLD/"plan.json")
    require(plan["code"]["agent.py"]==digest(Path(a.__file__)) and read(OLD/"B/plan.json")==plan,"Architecture")
    cases = []
    for t in PRIOR+FRESH:
        if t in PRIOR:
            c = next(x for x in plan["cases"] if x["trace"]==t)
            route = dest/c["route"]
            shutil.copyfile(OLD/"B"/route.name,route)
            h = c["sha"]
        else:
            route,h = generate(dest,"directional",t,"validation")
        cases.append(dict(trace=t,route=route.name,sha=h,panel="old" if t in PRIOR else "fresh"))
    require(len(set(x["sha"] for x in cases))==len(cases),"Duplicates")
    save(dest/"plan.json",dict(base="151709f",code=digest(Path(__file__)),cases=cases,arms=ARMS,
        source=digest(OLD/"complete.json"),workers=5,split="validation",seed_offset=10000,
        primary="fresh B minus graded, failures then paired mean delay on common complete routes",
        graded="0 for negative current advantage, 5 through 2.5, 10 through 5, 15 above",
        sensitivity="binary sign, 5s reconsideration, 1s cap45 and original pressure",
        replacement="graded at one junction, frozen B at the other"))
    check(dest)
    rows = []
    with ProcessPoolExecutor(5,initializer=setup) as pool:
        jobs = [pool.submit(run,dest,c,k,s) for c in cases for k,s in ARMS]
        for f in as_completed(jobs):
            rows.append(f.result())
            if len(rows)%23==0:
                print(len(rows),round(time.monotonic()-start,1),flush=True)
    save(dest/"results.json",sorted(rows,key=lambda x:(x["trace"],x["arm"],x["model"])))
    save(dest/"complete.json",dict(seconds=time.monotonic()-start,
        hashes={f:digest(dest/f) for f in ("plan.json","results.json","gate.json")}))


if __name__=="__main__":
    main()
