"""Intervene once at an observed, legal age-30 switch."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
import tempfile
import time
from research.phase28.dev import Dual
from research.phase29.collect import (ROOT,prior,Intervention,Pair,weights,LIGHTS,load,
    read,require,digest,save,evaluate,LIMIT,timeout_only,prefix)

DURATIONS = (0,5,10,15,20,30)
FOCUS = (1833,1840,1834,1948,1943)
OLD = ROOT/"runs/phase34-37r63fkb"


def design():
    records = load(ROOT/"results/phase34/changes.csv")
    ids = list(FOCUS)+[int(x["trace"]) for x in records if x["timing"]=="late" and x["trace"]!="1943"]
    for j in LIGHTS:
        ids += [int(x["trace"]) for x in records if x["timing"]=="shared" and x["light"]==j][:3]
    require(len(ids)==len(set(ids))==16,"Coverage")
    cases = []
    for t in ids:
        if t==1833:
            root,arm = ROOT/"runs/phase33-qfrjxyqq","traffic"
        elif t<1900:
            root,arm = ROOT/"runs/phase31-cgjepsnj","warning"
        else:
            root,arm = OLD/"full","traffic"
        obj = read(root/f"{t}-{arm}.json")
        p = root/obj["folder"]
        require(all(digest(p/f)==v for f,v in obj["hashes"].items()) and
                digest(p/obj["route"])==obj["sha"],"Reference")
        m = read(p/"manifest.json")
        a = m["adapter"]["trigger"]
        cases.append(dict(trace=t,light=a["light"],t=a["t"],route=obj["route"],sha=obj["sha"],
            reference=p.relative_to(ROOT).as_posix(),seed=m["seed"],focus=t in FOCUS))
    return cases


class Branch(Dual,Intervention):
    def choose(self,j,state,request):
        if j in self.ends and self.t==self.trigger:
            require(state[-1]==0,"Not at minimum")
            self.snapshot = prior.snapshot(self.conn,self.out/"before.xml")
            self.observed = list(state)
        return super().choose(j,state,request)


def run(dest,c,d):
    require(d in DURATIONS,"Duration")
    base = ROOT/c["reference"]
    route = base/c["route"]
    trace = c["trace"]
    require(digest(route)==c["sha"] and 1800<=trace<1980 and c["seed"]==10000+trace,"Demand")
    p = Pair(11)
    p.agents = {k:prior.bank["15A",11,k] for k in LIGHTS}
    p.initial = {k:weights(a) for k,a in p.agents.items()}
    trial = Branch(route,p,"validation",0,250)
    trial.policy_name = f"duration-{trace}-{d}"
    trial.spec = prior.target(2+3*(trace%2),"J1")
    trial.forced,trial.label = 0,"reference"
    trial.ends,trial.trigger,trial.overrides = {c["light"]:c["t"]+d},c["t"],[]
    r = evaluate(dest,route,c["seed"],trial.policy_name,LIMIT,trial)
    path = dest/r["folder"]
    require(r["status"]=="ok" or timeout_only(r),str(r.get("error")))
    old = read(base/"manifest.json")
    for k in ("inputs","config","seed","scheduled","arguments","sumo","python"):
        require(r[k]==old[k],k)
    require(not r["adapter"]["training"] and not r["teleports"] and not r["collision_samples"],"Safety")
    for k in LIGHTS:
        a = r["adapter"][k]
        require(a["before"]==a["after"]==p.initial[k]==old["adapter"][k]["before"]
            and a["epsilon_end"]==a["random_actions"]==0,"Frozen")
    require(trial.overrides[0]==[c["t"],c["light"],1,int(d==0)],"Natural switch")
    for name,n in (("signals.csv",2*c["t"]),("queues.csv",c["t"])):
        require(prefix(base/name,n)==prefix(path/name,n),"Prehistory")
    obj = dict(**c,duration=d,folder=path.name,snapshot=trial.snapshot,state=trial.observed,
        hashes={f:digest(path/f) for f in ("manifest.json","signals.csv","queues.csv","trips.xml",
            "before.xml","J1/monitor.csv","J2/monitor.csv")})
    save(dest/f"{trace}-{d}.json",obj)
    return obj


def main():
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase36-"))
    print(dest,flush=True)
    cases = design()
    save(dest/"design.json",dict(cases=cases,durations=DURATIONS,base="81f0c85",
        code=digest(Path(__file__)),workers=5,primary="clearance and outstanding through 6000",
        controls="other late cases and first three shared per junction"))
    prior.check(dest)
    rows = []
    with ProcessPoolExecutor(5,initializer=prior.setup) as pool:
        jobs = [pool.submit(run,dest,c,d) for c in cases for d in DURATIONS]
        for f in as_completed(jobs):
            rows.append(f.result())
            if len(rows)%12==0:
                print(len(rows),round(time.monotonic()-start,1),flush=True)
    save(dest/"results.json",sorted(rows,key=lambda x:(x["trace"],x["duration"])))
    save(dest/"complete.json",dict(seconds=time.monotonic()-start,
        hashes={f:digest(dest/f) for f in ("design.json","results.json")}))


if __name__=="__main__":
    main()
