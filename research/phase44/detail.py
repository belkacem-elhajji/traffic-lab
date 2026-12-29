"""Event timing, completed service and sequential reasons for retaining B."""
import sys
import tempfile
from pathlib import Path
from statistics import mean
from research.phase44.audit import ROOT,read,save,digest,require,export,load,trips


def reason(q,t,last):
    if t<120:
        return "short_history"
    recent = q[t-120:t]
    if mean(int(x["E0_0"]) for x in recent)<12:
        return "main_below_threshold"
    if any(mean(int(x[l]) for x in recent)>5 for l in ("-E2_0","-E3_0")):
        return "side_backlog"
    if any(int(recent[-1][l]) for l in ("-E2_0","-E3_0")):
        return "side_stopped"
    if t-last<120:
        return "cooldown"
    return "cancel"


def main(src,diag):
    out = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="detail44-"))
    print(out,flush=True)
    require(digest(src/"results.json")==read(src/"complete.json")["hashes"]["results.json"],"Source")
    activity = []
    for r in read(src/"results.json"):
        if r["arm"]!="guard":
            continue
        path = src/r["folder"]
        require(all(digest(path/f)==r["hashes"][f] for f in ("queues.csv","decisions.json")),"Evidence")
        q = load(path/"queues.csv")
        last = -120
        for e in read(path/"decisions.json"):
            if e["light"]=="J1" and e["phase"]==0 and e["model_index"] and e["pressure_index"]==0:
                flag = reason(q,e["t"],last)
                require((flag=="cancel")==bool(e["index"]==0),"Guard")
                if flag=="cancel":
                    last = e["t"]
                activity.append(dict(trace=r["trace"],panel=r["panel"],seed=r["model"],t=e["t"],reason=flag))
    export(out/"activity.csv",activity)
    rows = load(diag/"diagnosis.csv")
    hashes = read(diag/"diagnosis.json")["hashes"]
    require(len(rows)==27,"Coverage")
    events,service = [],[]
    final = rows[0]["J2_occupants"].split()
    for r in rows:
        path = diag/r["folder"]
        require(all(digest(path/f)==h for f,h in hashes[path.name].items()),"Hash")
        mon = load(path/"J2/monitor.csv")
        q,sig = load(path/"queues.csv"),load(path/"signals.csv")
        end = {x["id"]:float(x["arrival"]) for x in trips(path)}
        for item in final:
            lane,i = item.split("=")
            seen = [int(x["t"]) for x in mon if item in x["occupants"].split()]
            events.append(dict(kind=r["kind"],restore=r["restore"],vehicle=i,lane=lane,
                first=min(seen,default=None),seconds=len(seen),arrival=end.get(i)))
        for j in ("J1","J2"):
            signals = [v for v in sig if v["light"]==j and int(v["t"])>=1888]
            service.append(dict(kind=r["kind"],restore=r["restore"],light=j,
                switches=sum(x["applied"]=="switch" for x in signals),
                cross_s=sum(x["actual"]=="0" for x in signals),main_s=sum(x["actual"]=="2" for x in signals)))
        if r["kind"]=="target" and r["restore"] in ("","1834","1910"):
            export(out/("timeline"+r["restore"]+".csv"),[dict(t=t,j1_phase=sig[2*t-2]["actual"],j2_phase=sig[2*t-1]["actual"],
                to_J1=q[t-1]["-E1_0"],to_J2=q[t-1]["E1_0"],gap=mon[t-1]["gap"],
                occupants=mon[t-1]["occupants"]) for t in range(1750,2101)])
    export(out/"vehicles.csv",events)
    export(out/"service.csv",service)
    save(out/"detail.json",dict(code=digest(Path(__file__)),source=digest(src/"complete.json"),
        replay=digest(diag/"diagnosis.json")))


if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]))
