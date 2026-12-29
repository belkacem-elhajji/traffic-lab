"""Offline diagnosis using only Phase 37 matched J2 decisions."""
import tempfile
from pathlib import Path
import xml.etree.ElementTree as ET
from hashlib import sha256
from research.phase28.core import geometry,features
from research.phase37.audit import ROOT,digest,require,read,load,save,export,paired

SRC = ROOT/"runs/phase37-qvkiju0i"
OLD = ROOT/"results/phase37"
FOCUS = (1520,1524)
ARMS = (0,5,10,15)


def conflict(history,t,geo):
    dwell = {}
    for m in history[:t]:
        dwell = {k:dwell.get(k,0)+1 for k in m["occupants"].split()}
    overlap,long = features(dwell,*geo)
    return overlap,long


def rules(x):
    jam = x["down"]>=18
    persistent = x["gap"]>=10 and x["long"]>=10
    return dict(switch=False,always=True,downstream=jam,conflict=persistent,
                both=jam and persistent,either=jam or persistent)


def flow(rows,t,n):
    require(len(rows)>=t+n,"Short follow-up")
    return sum(int(m["flow"]) for m in rows[t:t+n])


def observe(path,t):
    net = path/"network2.net.xml"
    state = ET.parse(path/"before.xml").getroot()
    require(float(state.get("time"))==t,"State clock")
    lane = state.find("lane[@id='-E1_0']")
    ids = lane[0].get("value").split() if lane is not None else []
    positions = [float(v.get("pos").split()[0]) for v in state.findall("vehicle") if v.get("id") in ids]
    require(len(ids)==len(positions),"Snapshot")
    q = load(path/"queues.csv")[t-1]
    sig = load(path/"signals.csv")[2*t:2*t+2]
    require(int(q["end_s"])==t and sig[1]["previous"]=="2" and sig[1]["age_before"]=="30"
            and sig[1]["applied"]=="switch","Clock")
    out = dict(down=int(q["-E1_0"]),vehicles=len(ids),nearest_front_m=min(positions,default=None),
        reverse=int(q["E1_0"]),other_phase=sig[0]["previous"],other_age=sig[0]["age_before"])
    for j,key in (("J2",""),("J1","other_")):
        rows = load(path/j/"monitor.csv")[:t]
        m = rows[-1]
        require(int(m["t"])==t,"Sensor clock")
        overlap,long = conflict(rows,t,geometry(net,j))
        out.update({key+k:v for k,v in dict(gap=int(m["gap"]),overlap=overlap,long=long,
            occupants=m["occupants"],past30=flow(rows,t-30,30)).items()})
    return out


def follow(path,t,trace,d):
    q = load(path/"queues.csv")
    sig = load(path/"signals.csv")
    for j in ("J1","J2"):
        mon = load(path/j/"monitor.csv")
        geo = geometry(path/"network2.net.xml",j)
        last = mon[-1]
        for n in (5,10,15,30,60,120,300,600):
            if t+n>len(mon):
                continue
            r = mon[t+n-1]
            yield dict(trace=trace,duration=d,light=j,elapsed=n,flow=flow(mon,t,n),
                phase=sig[2*(t+n-1)+int(j=="J2")]["actual"],
                down=q[t+n-1]["-E1_0"],reverse=q[t+n-1]["E1_0"],gap=r["gap"],
                overlap=conflict(mon,t+n,geo)[0],occupants=r["occupants"],
                final_gap=last["gap"],last_exit=len(mon)-int(last["gap"]),
                final_occupants=last["occupants"],final_overlap=conflict(mon,len(mon),geo)[0])


def compare(panel,scope):
    for name in rules(panel[0]):
        selected = [(r,10 if rules(r)[name] else 0) for r in panel]
        row = dict(scope=scope,rule=name,n=len(panel),extend=sum(d>0 for r,d in selected),
            failures=sum(r[d]["failed"] for r,d in selected),
            unfinished=sum(r[d]["unfinished"] for r,d in selected))
        for key in ("burden","entry_wait","mean_delay_s","remaining_wait","worst_origin_mean_s"):
            diffs = [r[d][key]-r[0][key] for r,d in selected if
                     key in ("burden","entry_wait") or not (r[0]["failed"] or r[10]["failed"])]
            row[key+"_n"] = len(diffs)
            row[key],row[key+"_lo"],row[key+"_hi"] = paired(diffs)
            row[key+"_hurt"] = sum(x>0 for x in diffs)
        yield row


def main():
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase38-"))
    print(dest,flush=True)
    require(digest(SRC/"results.json")==read(OLD/"audit.json")["source"]["hashes"]["results.json"]
            ==read(OLD/"check.json")["source"],"Provenance")
    objs = {(o["trace"],o["arm"]):o for o in read(SRC/"results.json")}
    runs = {(int(r["trace"]),int(r["duration"])):r for r in load(OLD/"runs.csv") if r["light"]=="J2"}
    pending = {(int(r["trace"]),int(r["duration"])):r for r in load(OLD/"pending.csv")}
    require(len(runs)==120,"Coverage")
    panel,history,table = [],[],[]
    for trace in sorted({i for i,d in runs}):
        base = runs[trace,0]
        t = int(base["t"])
        x = dict(trace=trace,regime=base["regime"],t=t,score=int(base["score"]))
        arms = {}
        for d in ARMS:
            o = objs[trace,d]
            p = SRC/o["folder"]
            r = runs[trace,d]
            m = read(p/"manifest.json")
            info = m["adapter"]["trigger"]
            require(all(digest(p/f)==h for f,h in (o["hashes"]|m["inputs"]).items())
                and info["snapshot"]==base["snapshot"]==sha256(ET.tostring(
                    ET.parse(p/"before.xml").getroot())).hexdigest()
                and info["t"]==t and info["light"]=="J2" and m["unfinished"]==int(r["unfinished"])
                and not m["teleports"] and not m["collision_samples"],"Evidence")
            if not d:
                x.update(observe(p,t))
            if trace in FOCUS:
                history.extend(follow(p,t,trace,d))
            arms[d] = dict(failed=int(r["failed"]),unfinished=int(r["unfinished"]),
                burden=float(r["burden"]),entry_wait=float(r["entry_wait"]),
                mean_delay_s=m.get("mean_delay_s"),worst_origin_mean_s=m.get("worst_origin_mean_s"),
                remaining_wait=float(pending[trace,d]["remaining_wait"]))
            x["unfinished_"+str(d)] = arms[d]["unfinished"]
            x["outstanding_"+str(d)] = arms[d]["burden"]
        x.update(delta10=arms[10]["burden"]-arms[0]["burden"])
        table.append(x)
        panel.append(x|arms)
    export(dest/"states.csv",table)
    export(dest/"history.csv",history)
    scopes = dict(all=panel,surge=[r for r in panel if r["regime"]=="surge"],
        directional=[r for r in panel if r["regime"]=="directional"],
        controls=[r for r in panel if r["trace"] not in FOCUS],
        surge_controls=[r for r in panel if r["trace"] not in FOCUS and r["regime"]=="surge"])
    export(dest/"rules.csv",[row for k,g in scopes.items() for row in compare(g,k)])
    save(dest/"audit.json",dict(base="0a843f3",code=digest(Path(__file__)),arms=ARMS,
        inputs={k:digest(OLD/k) for k in ("runs.csv","pending.csv","audit.json","check.json")},
        source=digest(SRC/"results.json"),verified=len(runs)))


if __name__=="__main__":
    main()
