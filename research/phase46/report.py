"""Report equal-state differences. Bootstrap whole validation traces with paired actions."""
from pathlib import Path
import tempfile,sys
from statistics import mean
import numpy as np
from research.phase46 import pilot as p
from research.phase46.pilot import SRC,ROOT,read,save,digest,require,options,schedule
from research.phase40.audit import trips,export
from research.evaluate import p95


def duration(c,rule):
    d = c["seconds"]
    if rule=="adaptive":
        rule = {"recent":"keep","moving":"short","clear":"switch","drain":"keep"}[c["group"]]
    if rule=="moving_veto":
        return d if c["moving"] else 0
    if rule=="recent_veto":
        return d if c["recent"] else 0
    return {"keep":d,"short":d-5,"switch":0}[rule]


def area(start,end,t):
    return max(0,min(end,t+120)-max(start,t))


def outcome(path,c):
    m = read(path/"manifest.json")
    due = schedule(path/c["route"])
    data = trips(path)
    arrivals = {x["id"]:float(x["arrival"]) for x in data if float(x["arrival"])>=0}
    require(len(due)==m["scheduled"]==len(arrivals)+m["unfinished"],"Accounting")
    require(not m["teleports"] and not m["collision_samples"],"Safety")
    r = dict(unfinished=m["unfinished"],completion=100*m["arrived_at_horizon"]/len(due),
             queue=m["p95_network_queue"],stopped=m.get("mean_stopped_s"))
    loss = {x["id"]:float(x["timeLoss"])+float(x["departDelay"]) for x in data if x["id"] in arrivals}
    for l,name in ((None,"net"),("E0","main"),("-E2","side2"),("-E3","side3")):
        ids = [i for i in due if not l or due[i][1]==l]
        r[name+"_120"] = sum(area(due[i][0],arrivals.get(i,6000),c["t"]) for i in ids)
        r[name+"_burden"] = mean(arrivals.get(i,6000)-due[i][0] for i in ids)
        x = [loss[i] for i in ids if i in loss]
        ok = len(x)==len(ids)
        r[name] = mean(x) if ok else None
        r[name+"_tail"] = p95(x) if ok else None
        if ok:
            expected = m["origin_delay"][l]["mean_s"] if l else m["mean_delay_s"]
            require(abs(expected-r[name])<.0001,"Delay")
    return r


def summarize(rows,keys):
    traces = sorted({c["trace"] for c in rows})
    seeds = sorted({c["seed"] for c in rows})
    rng = np.random.default_rng(4600)
    draws = rng.integers(len(traces),size=(5000,len(traces)))
    result = []
    for k in keys:
        if any(c[k] is None for c in rows):
            continue
        x = np.array([c[k] for c in rows])
        sums,counts = np.array([(sum(c[k] for c in rows if c["trace"]==t),
                                  sum(c["trace"]==t for c in rows)) for t in traces]).T
        boot = sums[draws].sum(1)/counts[draws].sum(1)
        seed_means = [mean(c[k] for c in rows if c["seed"]==s) for s in seeds]
        result.append(dict(metric=k,n=len(rows),traces=len(traces),seeds=len(seeds),
            delta=float(x.mean()),lo=float(np.percentile(boot,2.5)),hi=float(np.percentile(boot,97.5)),
            lower=int(sum(x< -1e-7)),higher=int(sum(x>1e-7)),seed_min=min(seed_means),seed_max=max(seed_means)))
    return result


def main(src):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="report46-"))
    print(dest,flush=True)
    plan = read(src/"plan.json")
    cases = plan["cases"]
    require(plan["code"]==digest(Path(p.__file__)) and cases==p.select(),"Plan")
    require(all(digest(src/f)==h for f,h in read(src/"complete.json")["hashes"].items()),"Integrity")
    results = read(src/"results.json")
    table = {(r["case"],r["duration"]):r for r in results}
    require(len(results)==len(table)==sum(len(options(c["seconds"])) for c in cases),"Coverage")
    raw,paired,summary = [],[],[]
    for c in cases:
        vals = {}
        for d in [c["seconds"],*options(c["seconds"])]:
            if d==c["seconds"]:
                path = SRC/c["folder"]
            else:
                item = table[c["case"],d]
                path = src/item["folder"]
                require(all(digest(path/f)==h for f,h in item["hashes"].items()),"Evidence")
            vals[d] = outcome(path,c)
            raw.append(dict(**c,duration=d,path=path.name,**vals[d]))
        keep = vals[c["seconds"]]
        for rule in ("switch","short","adaptive","moving_veto","recent_veto"):
            d = duration(c,rule)
            x = vals[d]
            diff = {k:x[k]-keep[k] if None not in (x[k],keep[k]) else None for k in keep}
            paired.append(dict(**c,rule=rule,duration=d,**diff))
        if c["seconds"]>5:
            d = c["seconds"]-5
            diff = {k:vals[d][k]-vals[0][k] if None not in (vals[d][k],vals[0][k]) else None for k in keep}
            paired.append(dict(**c,rule="short_minus_switch",duration=d,**diff))
    export(dest/"outcomes.csv",raw)
    export(dest/"paired.csv",paired)
    for group in ("active","recent","moving","clear","drain"):
        for subset in ("all","long","five"):
            for rule in ("switch","short","adaptive","moving_veto","recent_veto","short_minus_switch"):
                if rule=="short_minus_switch" and subset!="long":
                    continue
                if group!="active" and rule not in ("switch","short","short_minus_switch"):
                    continue
                rows = [r for r in paired if r["rule"]==rule and
                    (r["group"]==group or group=="active" and r["t"]<1500) and
                    (subset=="all" or (subset=="long")== (r["seconds"]>5))]
                if rows:
                    summary.extend(dict(group=group,subset=subset,rule=rule,**r) for r in summarize(rows,keep))
    export(dest/"summary.csv",summary)
    save(dest/"audit.json",dict(code=digest(Path(__file__)),source=digest(src/"complete.json"),
         states=len(cases),branches=len(results),unfinished=sum(r["unfinished"] for r in raw),
         collisions=0,teleports=0,hashes={f:digest(dest/f) for f in ("outcomes.csv","paired.csv","summary.csv")}))


if __name__=="__main__":
    main(Path(sys.argv[1]))
