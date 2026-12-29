"""Separate retrospective event labels from causal sensor rules."""
import sys
import tempfile
from pathlib import Path
from research.phase28 import core
from research.phase28.core import geometry,features,flags,RULES
from research.phase27.audit import classify,interval,load,trips,read,save,export,require,digest,ROOT
from research.phase28.collect import TRACES


def score(times,onset):
    candidates = [onset-t for t in times if onset and 0<onset-t<=60]
    return dict(first=min(times,default=None),seconds=len(times),lead=max(candidates,default=None),
                late=min((t-onset for t in times if onset and t>=onset),default=None))


def inspect(src,obj):
    path = src/obj["folder"]
    require(all(digest(path/f)==h for f,h in obj["hashes"].items()),"Evidence")
    m = read(path/"manifest.json")
    trace = obj["trace"]
    require(m["seed"]==10000+trace and not m["collision_samples"] and not m["teleports"],"Run")
    if "sha" in obj:
        require(digest(src/obj["route"])==obj["sha"]==m["inputs"][obj["route"]],"Demand")
    arrivals = [float(x["arrival"]) for x in trips(path) if float(x["arrival"])>=0]
    require(len(arrivals)==m["scheduled"]-m["unfinished"]==m["arrived"],"Trips")
    sig = load(path/"signals.csv")
    queues = load(path/"queues.csv")
    results,examples = [],[]
    for j in ("J1","J2"):
        mon = load(path/j/"monitor.csv")
        signals = [v for v in sig if v["light"]==j]
        require(len(mon)==len(queues)==len(signals)==m["end_s"],"Duration")
        outcome,start = classify(mon,m["unfinished"],max(arrivals,default=-1))
        lanes,foes = geometry(path/"network2.net.xml",j)
        incoming,exit_lane = ((("-E1","E0","-E2","-E3"),"E1") if j=="J1" else
                              (("E1","-E4","-E5","-E6"),"-E1"))
        hits = {(name,mode):[] for name in RULES for mode in ("continuous","legal")}
        gap,dwell = 0,{}
        for i,r in enumerate(mon[:-1],1):
            s,q = signals[i],queues[i-1]
            require(int(s["t"])==int(q["end_s"])==int(r["t"])==i,"Clock")
            gap = 0 if int(r["flow"]) else gap+1
            dwell = {k:dwell.get(k,0)+1 for k in r["occupants"].split()}
            one,two = (sorted(dwell.values(),reverse=True)+[0,0])[:2]
            require((gap,one,two)==tuple(int(r[k]) for k in ("gap","first","second")),"History")
            overlap,pair = features(dwell,lanes,foes)
            phase,age = int(s["previous"]),int(s["age_before"])
            halted = sum(int(q[k+"_0"]) for k in incoming)
            down = int(q[exit_lane+"_0"])
            legal = s["legal"]=="hold|switch"
            values = flags(halted,down,phase,age,gap,one,two,overlap,pair)
            for name,hit in values.items():
                if hit:
                    hits[name,"continuous"].append(i)
                    if legal:
                        hits[name,"legal"].append(i)
            if (start and start-65<=i<=start+35) or (values["persistent"] and
                    (legal or len(hits["persistent","continuous"])==1)):
                examples.append(dict(trace=trace,light=j,t=i,phase=phase,age=age,legal=legal,
                    halted=halted,down=down,gap=gap,first=one,second=two,overlap=overlap,
                    long_pair=pair,alarm=values["persistent"],occupants=r["occupants"]))
        for (k,mode),times in hits.items():
            results.append(dict(trace=trace,light=j,outcome=outcome,onset=start,rule=k,
                mode=mode,**score(times,start)))
    service = dict(trace=trace,**{k:m.get(k) for k in ("scheduled","arrived_at_horizon","arrived",
        "unfinished","end_s","mean_delay_s","p95_delay_s","mean_stopped_s","worst_origin_mean_s",
        "p95_network_queue","teleports","collision_samples")})
    return results,examples,service


def summarize(rows):
    for k in RULES:
        for mode in ("continuous","legal"):
            g = [x for x in rows if x["rule"]==k and x["mode"]==mode]
            clear = {x["trace"] for x in g if x["outcome"]=="clear"}
            fp = {x["trace"] for x in g if x["trace"] in clear and x["seconds"]}
            bad = [x for x in g if x["onset"]]
            lo,hi = interval(len(fp),len(clear)) or (None,None)
            yield dict(rule=k,mode=mode,cleared=len(clear),false_runs=len(fp),low=lo,high=hi,
                events=len(bad),timely=sum(x["lead"] is not None for x in bad),
                false_J1=sum(x["light"]=="J1" and bool(x["seconds"]) and x["trace"] in clear for x in g),
                false_J2=sum(x["light"]=="J2" and bool(x["seconds"]) and x["trace"] in clear for x in g))


def main(src):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="audit28-"))
    print(dest,flush=True)
    data = read(src/"results.json")
    if (src/"protocol.json").exists():
        plan = read(src/"protocol.json")
        require(plan["logic"]==digest(Path(core.__file__)) and
                plan["code"]==digest(Path(__file__).with_name("collect.py")) and
                plan["sensor"]==digest(Path(__file__).with_name("dev.py")),"Frozen")
        require(all(digest(src/f)==h for f,h in read(src/"complete.json")["hashes"].items()),"Run")
        require([x["trace"] for x in data]==list(TRACES) and len({x["sha"] for x in data})==len(TRACES),"Panel")
    rows,examples,services = [],[],[]
    for obj in data:
        r,e,s = inspect(src,obj)
        rows.extend(r)
        examples.extend(e)
        services.append(s)
    for name,items in (("lights",rows),("summary",list(summarize(rows))),("service",services),("examples",examples)):
        if items:
            export(dest/(name+".csv"),items)
    save(dest/"audit.json",dict(code=digest(Path(__file__)),rules=digest(Path(core.__file__)),
        source=digest(src/"results.json"),runs=len(data)))


if __name__=="__main__":
    main(Path(sys.argv[1]))
