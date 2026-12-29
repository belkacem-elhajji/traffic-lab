"""Frozen J1 cross-street correction on matched validation traffic."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
import tempfile
import time
from research.phase42 import pilot as prior
from research.phase42.pilot import (ROOT,OLD,read,save,digest,require,weights,SEEDS,setup,
    a,verify,load,timeout_only,check,evaluate,LIMIT,generate,Request)
from research.demand import REGIMES
from research.phase45.offline import LANES,schedule
from bisect import bisect_left

TRACES = tuple(range(2900,2924))
LEARNED = ("B","guard","demand","pending","combined")
RULES = ("fixed30","scripted","actuated","pressure")
ARMS = [(k,s) for k in LEARNED for s in SEEDS]+[(k,0) for k in RULES]


def gate(kind,t,last,e):
    if kind=="B" or t<120 or t-last<120 or not e["clear"]:
        return False
    if kind=="guard":
        return e["main_sum"]>=1440
    d,w = e["recent"],e["waiting"]
    if sum(w[1:]):
        return False
    demand = d[0]>=max(18,2*sum(d[1:]))
    pending = w[0]>=10
    return (kind in ("demand","combined") and demand) or (kind in ("pending","combined") and pending)


def candidate(e):
    return e["light"]=="J1" and e["phase"]==0 and e["model_index"]>0 and e["pressure_index"]==0


def identical(kind,events):
    last = -120
    for e in events:
        cancel = candidate(e) and gate(kind,e["t"],last,e)
        if e["index"]!=(0 if cancel else e["model_index"]):
            return False
        if cancel:
            last = e["t"]
    return True


class Trial(prior.Committed):
    last = -120

    def start(self,c,out,groups):
        import traci.constants as tc
        super().start(c,out,groups)
        self.conn = c
        self.ids = tc.VAR_DEPARTED_VEHICLES_IDS
        c.simulation.subscribe([tc.VAR_ARRIVED_VEHICLES_NUMBER,tc.VAR_DEPARTED_VEHICLES_NUMBER,
            tc.VAR_COLLIDING_VEHICLES_NUMBER,tc.VAR_TELEPORT_STARTING_VEHICLES_NUMBER,self.ids])
        self.entered = dict.fromkeys(LANES,0)
        self.starts = [sorted(d for d,l in self.origins.values() if l==k) for k in LANES]
        self.count = 0

    def after_step(self,t,q,r):
        super().after_step(t,q,r)
        ids = self.conn.simulation.getSubscriptionResults()[self.ids]
        self.count += len(ids)
        require(self.count==r["departed"],"Entry count")
        for i in ids:
            d,l = self.origins[i]
            require(d<=t,"Future demand")
            if l in LANES:
                self.entered[l] += 1

    def act(self,j,clock,q,n,request):
        req = super().act(j,clock,q,n,request)
        if j=="J1" and clock.age==30 and clock.phase==0:
            e = self.active[j]
            if candidate(e):
                t = self.t
                recent = self.qhistory[-120:]
                e["clear"] = all(q[l]==0 and sum(x[l] for x in recent)<=600 for l in ("-E2_0","-E3_0"))
                e["main_sum"] = sum(x["E0_0"] for x in recent)
                e["recent"] = [bisect_left(x,t)-bisect_left(x,t-120) for x in self.starts]
                e["waiting"] = [bisect_left(x,t)-self.entered[k] for x,k in zip(self.starts,LANES)]
                if gate(self.kind,t,self.last,e):
                    e["index"] = 0
                    self.last = t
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
        adapter.origins = schedule(route)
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
    obj = dict(**c,arm=k,executed=k,model=s,folder=r["folder"],hashes={f:digest(path/f) for f in files})
    save(dest/f"{name}-{c['trace']}.json",obj)
    return obj


def group(dest,c,s):
    # Deterministic policies with identical actions along a complete path share that path.
    results,paths = [],[]
    for k in LEARNED:
        for obj,events in paths:
            if identical(k,events):
                item = dict(obj,arm=k)
                save(dest/f"{k}{s}-{c['trace']}.json",item)
                break
        else:
            item = run(dest,c,k,s)
            events = read(dest/item["folder"]/"decisions.json")
            require(identical(k,events),"Collected policy")
            paths.append((item,events))
        results.append(item)
    return results


def main():
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase45-"))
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
    save(dest/"plan.json",dict(base="cf40fba",code=digest(Path(__file__)),parent=digest(Path(prior.__file__)),
        cases=cases,arms=ARMS,source=digest(OLD/"complete.json"),workers=5,split="validation",seed_offset=10000,
        primary="combined minus B per regime, failures then paired mean delay on shared completions",
        signals="E0 due in last 120s >=18 and >=2x combined E2+E3, or >=10 E0 pending. Veto if either side pending.",
        target="J1 phase 0 age 30 only, switch if phase 2 pressure strictly higher",
        guard="target only with last 120s E0 mean >=12, each J1 side mean <=5 and zero halted now, >=120s between cancellations",
        fairness="E2 and E3 separately, no increase in mean or p95 trip delay or unfinished counts. Report entry and completion. No assumed acceptable penalty.",
        reference="Phase 44 guard, separate demand and pending arms, fixed30, fixed42, actuated and pressure"))
    check(dest)
    rows = []
    with ProcessPoolExecutor(5,initializer=setup) as pool:
        jobs = [job for c in cases for job in
                ([pool.submit(group,dest,c,s) for s in SEEDS]+[pool.submit(run,dest,c,k,0) for k in RULES])]
        for f in as_completed(jobs):
            result = f.result()
            rows.extend(result if isinstance(result,list) else [result])
            if len(rows)%29==0:
                print(len(rows),round(time.monotonic()-start,1),flush=True)
    save(dest/"results.json",sorted(rows,key=lambda x:(x["trace"],x["arm"],x["model"])))
    save(dest/"complete.json",dict(seconds=time.monotonic()-start,
        hashes={f:digest(dest/f) for f in ("plan.json","results.json","gate.json")}))


if __name__=="__main__":
    main()
