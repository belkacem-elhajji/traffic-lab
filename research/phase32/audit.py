"""Read-only Phase 31 diagnostic. Run as python -m research.phase32.audit."""
import tempfile
from pathlib import Path
from research.phase31.audit import ROOT,load,read,save,export,require,digest,cal,core,trips,classify

SRC = ROOT/"runs/phase31-cgjepsnj"


def examine(obj):
    path = SRC/obj["folder"]
    require(all(digest(path/k)==h for k,h in obj["hashes"].items()),"Evidence")
    m = read(path/"manifest.json")
    sig = load(path/"signals.csv")
    q = load(path/"queues.csv")
    mon = {j:load(path/j/"monitor.csv") for j in ("J1","J2")}
    last = max(float(r["arrival"]) for r in trips(path))
    j2 = mon["J2"]
    _,onset = classify(j2,m["unfinished"],last)
    tag = dict(trace=obj["trace"],arm=obj["arm"])
    result = dict(**tag,anchor=m["adapter"]["anchor"]["t"],trigger=m["adapter"]["trigger"],
        unfinished=m["unfinished"],end=m["end_s"],last_arrival=last,onset=onset,
        last_exit=len(j2)-int(j2[-1]["gap"]),final=j2[-1]["occupants"])
    windows = []
    for a,b in ((729,789),(789,819),(789,849),(789,1089),(789,1500)):
        windows.append(dict(**tag,start=a,end=b,
            J1=sum(int(r["flow"]) for r in mon["J1"][a:b]),
            J2=sum(int(r["flow"]) for r in j2[a:b]),
            E1=int(q[b-1]["E1_0"]),reverse=int(q[b-1]["-E1_0"]),
            halted=sum(int(v) for k,v in q[b-1].items() if k!="end_s")))
    if obj["trace"]!=1833:
        keys = set(j2[788]["occupants"].split())
        result["released"] = next(i for i in range(790,len(j2)) if not keys.intersection(j2[i-1]["occupants"].split()))
        result["next_exit"] = next(int(r["t"]) for r in j2[789:] if int(r["flow"]))
        if obj["arm"]=="original":
            clocks = [s for s in sig if s["light"]=="J2" and s["legal"]=="hold|switch"]
            i = next(i for i,s in enumerate(clocks) if int(s["t"])==789)
            raw = read(path/"J2-intervals.json")
            require(len(raw) in (len(clocks),len(clocks)-1) and sum(x["seconds"] for x in raw[:i])+30==789,"Clock")
            result.update(state=raw[i]["state"],queues=q[788],J2=j2[788],J1=mon["J1"][788])
    events = []
    if obj["arm"]=="original":
        groups = cal.validate_network(path/"network2.net.xml")
        for z,j in enumerate(("J1","J2")):
            dwell = {}
            geo = core.geometry(path/"network2.net.xml",j)
            for t,r in enumerate(mon[j][:-1],1):
                dwell = {k:dwell.get(k,0)+1 for k in r["occupants"].split()}
                s = sig[2*t+z]
                require(int(s["t"])==int(r["t"])==int(q[t-1]["end_s"])==t,"Alignment")
                if s["age_before"]=="30" and s["applied"]=="switch":
                    events.append(dict(trace=obj["trace"],light=j,t=t,phase=s["previous"],
                        pressure=cal.score(groups,j,int(s["previous"]),q[t-1]),
                        warning=cal.alert(dict(gap=int(r["gap"]),dwell=dwell),geo),
                        gap=int(r["gap"]),pair=core.features(dwell,*geo)[1]))
    return result,windows,events


def main():
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase32-"))
    print(dest,flush=True)
    require(all(digest(SRC/k)==v for k,v in read(SRC/"complete.json")["hashes"].items()),"Source")
    summary,flows,events = [],[],[]
    for obj in read(SRC/"results.json"):
        if obj["trace"] not in (1833,1834,1840):
            continue
        r,w,e = examine(obj)
        summary.append(r)
        flows.extend(w)
        events.extend(e)
    require(len(summary)==9,"Coverage")
    for x in summary:
        candidates = sorted((e for e in events if e["trace"]==x["trace"] and
            (e["warning"] if x["arm"]=="warning" else x["arm"]=="traffic" and e["pressure"]>=34)),
            key=lambda e:(e["t"],e["light"]))
        first = candidates[0] if candidates else None
        x["uncapped_first"] = first
        require(x["trigger"]==(dict(light=first["light"],t=first["t"],phase=int(first["phase"]))
            if first and first["t"]<=2100 else None),"Gate")
    save(dest/"cases.json",summary)
    export(dest/"flow.csv",flows)
    export(dest/"opportunities.csv",events)


if __name__=="__main__":
    main()
