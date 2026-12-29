"""Audit predecision warnings against independently classified final outcomes."""
from collections import Counter
import math
from pathlib import Path
import tempfile
import sys
import time
from research.phase25.audit import load,trips
from research.phase27.collect import ROOT,digest,require,TRACES,THRESHOLDS
from research.reporting.phase5 import export,read
from research.evaluate import save


def classify(mon,unfinished,last,window=300):
    if not unfinished:
        return "clear",None
    end = len(mon)
    if end<window or last>=end-window or int(mon[-1]["gap"])<window:
        return "other_timeout",None
    stuck = set(mon[-1]["occupants"].split())
    for row in mon[-window:]:
        stuck.intersection_update(row["occupants"].split())
    if len(stuck)<2:
        return "other_timeout",None
    t = end-window
    while t and stuck.issubset(mon[t-1]["occupants"].split()):
        t -= 1
    return "gridlock",t+1


def interval(k,n):
    if not n:
        return None
    z = 1.95996398454
    p = k/n
    h = z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))
    c = p+z*z/(2*n)
    d = 1+z*z/n
    return [max(0,(c-h)/d),min(1,(c+h)/d)]


def timing(times,start):
    if start is None:
        return None
    return max((start-t for t in times if 0<start-t<=60),default=None)


def inspect(src,obj):
    path = src/obj["folder"]
    require(all(digest(path/k)==h for k,h in obj["hashes"].items()),"Hash")
    m = read(path/"manifest.json")
    trace = obj["trace"]
    require(m["seed"]==10000+trace and m["inputs"][obj["route"]]==obj["sha"]==
            digest(src/obj["route"]) and not m["adapter"]["training"],"Inputs")
    mon = load(path/"monitor.csv")
    sig = [v for v in load(path/"signals.csv") if v["light"]=="J1"]
    queues = load(path/"queues.csv")
    require(len(mon)==len(sig)==len(queues)==m["end_s"],"Duration")
    visits = []
    dwell,gap = {},0
    for i,r in enumerate(mon,1):
        gap = 0 if int(r["flow"]) else gap+1
        dwell = {k:dwell.get(k,0)+1 for k in r["occupants"].split()}
        one,two = (sorted(dwell.values(),reverse=True)+[0,0])[:2]
        require((gap,one,two,i)==tuple(int(r[k]) for k in ("gap","first","second","t")),"History")
        if i==len(sig):
            break
        s,q = sig[i],queues[i-1]
        require(int(q["end_s"])==int(s["t"])==i,"Clock")
        if s["previous"]!="2" or s["age_before"]!="30":
            continue
        require(s["legal"]=="hold|switch","Legality")
        halted = sum(int(q[k]) for k in ("-E1_0","E0_0","-E2_0","-E3_0"))
        down = int(q["E1_0"])
        load_hit = halted>=80 and down>=18
        stall = gap>=10 and one>=30 and two>=10
        visits.append(dict(trace=trace,t=i,halted=halted,down=down,gap=gap,one=one,two=two,
            load=load_hit,stall=stall,warning=load_hit and stall,actual=s["applied"]))
    alerts = [v["t"] for v in visits if v["warning"]]
    require(alerts==m["adapter"]["alerts"],"Online vs offline")
    arrived = [float(v["arrival"]) for v in trips(path) if float(v["arrival"])>=0]
    require(len(arrived)==m["arrived"]==m["scheduled"]-m["unfinished"],"Accounting")
    last = max(arrived,default=-1)
    outcome,start = classify(mon,m["unfinished"],last)
    anchor = m["adapter"]["anchor"]
    row = dict(trace=trace,outcome=outcome,onset=start,last_arrival=last,
        anchor=anchor["t"] if anchor else None,opportunities=len(visits),alarms=len(alerts),
        first=alerts[0] if alerts else None,timely_lead=timing(alerts,start),
        load_alarm=any(x["load"] for x in visits),stall_alarm=any(x["stall"] for x in visits),
        on_road=m["departed"]-m["arrived"],pending=m["scheduled"]-m["departed"])
    for k in ("scheduled","arrived_at_horizon","arrived","unfinished","end_s","mean_delay_s",
              "p95_delay_s","mean_stopped_s","worst_origin_mean_s","p95_network_queue",
              "collision_samples","teleports"):
        row[k] = m.get(k)
    return row,visits


def main(src):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="audit27-"))
    print(dest,flush=True)
    protocol = read(src/"protocol.json")
    require(tuple(protocol["thresholds"])==THRESHOLDS and
        protocol["code"]==digest(Path(__file__).with_name("collect.py")),"Frozen protocol")
    rows,visits,objects = [],[],[]
    design = read(src/"design.json")
    require([x["trace"] for x in design]==list(TRACES),"Panel")
    start = time.monotonic()
    for c in design:
        f = src/f'{c["trace"]}.json'
        while not f.exists() or time.time()-f.stat().st_mtime<1:
            require(time.monotonic()-start<900,"Incomplete run")
            time.sleep(2)
        obj = read(f)
        require(c.items()<=obj.items(),"Assignment")
        objects.append(obj)
        row,v = inspect(src,obj)
        rows.append(row)
        visits.extend(v)
    done = read(src/"complete.json")
    require(all(digest(src/k)==h for k,h in done["hashes"].items()) and
            objects==read(src/"results.json"),"Integrity")
    export(dest/"runs.csv",rows)
    export(dest/"decisions.csv",visits)
    good = [x for x in rows if x["outcome"]=="clear"]
    bad = [x for x in rows if x["outcome"]=="gridlock"]
    fp = sum(bool(x["alarms"]) for x in good)
    tp = sum(x["timely_lead"] is not None for x in bad)
    save(dest/"audit.json",dict(code=digest(Path(__file__)),source=done,
        outcomes=Counter(x["outcome"] for x in rows),opportunities=len(visits),
        alerts=sum(x["warning"] for x in visits),false_runs=fp,wilson95=interval(fp,len(good)),
        load_false=sum(x["load_alarm"] for x in good),stall_false=sum(x["stall_alarm"] for x in good),
        timely=tp,timely_wilson95=interval(tp,len(bad)),anchors=sum(x["anchor"] is not None for x in rows)))


if __name__=="__main__":
    main(Path(sys.argv[1]))
