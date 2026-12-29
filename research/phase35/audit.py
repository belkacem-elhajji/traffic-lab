"""Matched discharge and per-origin trip accounting from saved simulations."""
import sys
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from statistics import mean
from research.phase35.replay import ROOT,read,require,evidence,verify,digest,save
from research.phase31.audit import load,trips,export,burden,cal,classify


def split(x):
    return float(x["departDelay"]),float(x["timeLoss"])


def origins(data,routes):
    a,b = data
    require(a.keys()==b.keys()==routes.keys(),"Vehicles")
    diff = {}
    for i in a:
        require(min(float(x[i]["arrival"]) for x in data)>=0,"Censored")
        diff[i] = tuple(y-x for x,y in zip(split(a[i]),split(b[i])))
    for k in ["all",*sorted(set(routes.values()))]:
        ids = [i for i in routes if k=="all" or routes[i]==k]
        values = [sum(diff[i]) for i in ids]
        yield dict(origin=k,n=len(ids),entry=mean(diff[i][0] for i in ids),
            on_road=mean(diff[i][1] for i in ids),delay=mean(values),total=sum(values),
            increased=sum(v>.005 for v in values),decreased=sum(v<-.005 for v in values))


def analyze(t,path,label,start,light):
    m = read(path/"manifest.json")
    sig = load(path/"signals.csv")
    qs = load(path/"queues.csv")
    monitors = {j:load(path/j/"monitor.csv") for j in ("J1","J2")}
    data = {x["id"]:x for x in trips(path)}
    done = [float(x["arrival"]) for x in data.values() if float(x["arrival"])>=0]
    require(len(done)==m["arrived"]==m["scheduled"]-m["unfinished"],"Trip count")
    _,onset = classify(monitors[light],m["unfinished"],max(done))
    tag = dict(trace=t,arm=label)
    phase = int(sig[2*start+int(light=="J2")]["previous"])
    groups = cal.validate_network(path/"network2.net.xml")
    pressure = cal.score(groups,light,phase,qs[start-1])
    s = dict(**tag,phase=phase,pressure=pressure,onset=onset,burden=burden(path,m),
        **{k:m.get(k) for k in ("scheduled","arrived","unfinished","end_s","mean_delay_s","p95_delay_s",
           "mean_stopped_s","worst_origin_mean_s","teleports","collision_samples")})
    windows = []
    for span in (0,30,60,120,300,600,900):
        end = start+span
        q = qs[end-1]
        require(int(q["end_s"])==end,"Clock")
        windows.append(dict(**tag,span=span,end=end,**{j:sum(int(r["flow"]) for r in rows[start:end])
            for j,rows in monitors.items()},arrivals=sum(v<end for v in done),
            entered=sum(0<=float(x["depart"])<end for x in data.values()),
            halted=sum(int(v) for k,v in q.items() if k!="end_s"),
            **{k:v for k,v in q.items() if k!="end_s"}))
    return s,windows,data


def main(src):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="audit35-"))
    print(dest,flush=True)
    obj = read(src/"verified.json")
    replay = src/"cutoff"/obj["folder"]
    require(all(digest(replay/k)==v for k,v in obj["hashes"].items()),"Replay")
    summary,flows = [],[]
    for t,start,j,base,ext in ((1948,789,"J2",replay,evidence(1948,"cutoff")),
                               (1943,2200,"J1",evidence(1943,"cutoff"),evidence(1943,"full"))):
        verify(base,ext,start,j)
        pair = []
        for label,p in (("normal",base),("extended",ext)):
            s,w,d = analyze(t,p,label,start,j)
            summary.append(s)
            flows.extend(w)
            pair.append(d)
        if t==1943:
            routes = {x.get("id"):x.find("route").get("edges").split()[0]
                      for x in ET.parse(base/"surge-1943.rou.xml").findall("vehicle")}
            rows = list(origins(pair,routes))
            require(abs(rows[0]["delay"]-(summary[-1]["mean_delay_s"]-summary[-2]["mean_delay_s"]))<.00011,"Delay")
            export(dest/"origins.csv",rows)
    export(dest/"summary.csv",summary)
    export(dest/"windows.csv",flows)
    save(dest/"audit.json",dict(code=digest(Path(__file__)),source=digest(src/"verified.json")))


if __name__=="__main__":
    main(Path(sys.argv[1]))
