"""Matched one-decision interventions on archived Phase 45 B trajectories."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
import tempfile,time,shutil,random
from research.phase45 import pilot as p
from research.phase45.pilot import (ROOT,read,save,digest,require,weights,setup,a,verify,load,
    timeout_only,check,evaluate,LIMIT,Request,schedule,prior)
from research.phase7.branches import prefix

SRC = ROOT/"runs/phase45-3061muuf"


def classify(t,moving,recent):
    if t>=1500:
        return "drain"
    if recent:
        return "recent"
    return "moving" if moving else "clear"


def select():
    ar = read(ROOT/"results/phase45/audit.json")
    require(digest(SRC/"complete.json")==ar["source"] and
            digest(SRC/"results.json")==read(SRC/"complete.json")["hashes"]["results.json"],"Archive")
    groups = {}
    for r in read(SRC/"results.json"):
        if r["arm"]!="B" or r["panel"]!="directional":
            continue
        path = SRC/r["folder"]
        require(all(digest(path/f)==h for f,h in r["hashes"].items()) and
                digest(SRC/r["route"])==r["sha"],"Reference")
        side = [t for t,l in schedule(SRC/r["route"]).values() if l in ("-E2","-E3")]
        for e in read(path/"decisions.json"):
            t = e["t"]
            if not p.candidate(e) or not p.gate("combined",t,-120,e):
                continue
            moving = round(40*(e["state"][1]+e["state"][5]))
            recent = sum(t-15<=d<t for d in side)
            group = classify(t,moving,recent)
            seconds = a.ACTIONS[e["index"]]
            key = r["trace"],r["model"],group,seconds>5
            groups.setdefault(key,[]).append(dict(trace=r["trace"],seed=r["model"],group=group,
                t=t,moving=moving,recent=recent,seconds=seconds,route=r["route"],folder=r["folder"]))
    rng = random.Random(4600)
    return [dict(rng.choice(rows),eligible=len(rows),case=i) for i,rows in enumerate(groups.values())]


def options(seconds):
    return sorted({0,seconds-5})


class Branch(p.Trial):
    kind = "B"
    def act(self,j,clock,q,n,request):
        req = super().act(j,clock,q,n,request)
        if j=="J1" and self.t==self.case["t"]:
            e = self.active[j]
            require(e["t"]==self.t and p.candidate(e) and p.gate("combined",self.t,-120,e)
                    and a.ACTIONS[e["index"]]==self.case["seconds"],"Eligibility")
            e["index"] = a.ACTIONS.index(self.duration)
            return Request.HOLD if self.duration else Request.SWITCH
        return req


def run(dest,c,d):
    s,t = c["seed"],c["t"]
    route = dest/c["route"]
    old = SRC/c["folder"]
    name = f'branch{c["case"]}d{d}'
    agent = prior.bank[s]
    b = Branch(name,agent,route,0)
    b.case,b.duration,b.origins = c,d,schedule(route)
    m = evaluate(dest,route,c["trace"]+10000,name,LIMIT,b)
    require(m["status"]=="ok" or timeout_only(m),str(m.get("error")))
    path = dest/m["folder"]
    ref = read(old/"manifest.json")
    require(all(ref[k]==m[k] for k in ("seed","inputs","config","arguments","scheduled","sumo","code")),"Settings")
    v = m["adapter"]
    require(v["weights"]==ref["adapter"]["weights"]==weights(agent)
            and v["updates"]==v["epsilon"]==v["random"]==0,"Frozen")
    for f,n in (("signals.csv",2*t),("queues.csv",t)):
        require(prefix(path/f,n)==prefix(old/f,n),"History")
    events = read(path/"decisions.json")
    verify(load(path/"signals.csv"),events,m["end_s"])
    e, = [e for e in events if e["index"]!=e["model_index"]]
    original, = [x for x in read(old/"decisions.json") if x["t"]==t and x["light"]=="J1"]
    require(a.ACTIONS[e["index"]]==d and all(e[k]==original[k] for k in original if k not in ("index","return")),"State")
    row = dict(case=c["case"],duration=d,folder=path.name,unfinished=m["unfinished"],
        hashes={f:digest(path/f) for f in ("manifest.json","decisions.json","signals.csv","queues.csv","trips.xml")})
    save(dest/(name+".json"),row)
    return row


def main():
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase46-"))
    print(dest,flush=True)
    cases = select()
    for route in {c["route"] for c in cases}:
        shutil.copyfile(SRC/route,dest/route)
    save(dest/"plan.json",dict(cases=cases,base="45d7d16",code=digest(Path(__file__)),
        source=digest(SRC/"complete.json"),workers=5,
        hypothesis="Keep for recent demand, shorten for moving only, switch for clear. Separate drain.",
        criterion="No failures or increases in either side mean or p95. Compare E0 and network delay to keeping."))
    check(dest)
    rows = []
    with ProcessPoolExecutor(5,initializer=setup) as pool:
        jobs = [pool.submit(run,dest,c,d) for c in cases for d in options(c["seconds"])]
        print(len(cases),len(jobs),flush=True)
        for f in as_completed(jobs):
            rows.append(f.result())
            if len(rows)%20==0:
                print(len(rows),round(time.monotonic()-start),flush=True)
    save(dest/"results.json",rows)
    save(dest/"complete.json",dict(seconds=time.monotonic()-start,
        hashes={f:digest(dest/f) for f in ("plan.json","results.json","gate.json")}))


if __name__=="__main__":
    main()
