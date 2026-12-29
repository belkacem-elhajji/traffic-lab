"""Passive two-junction warning audit on archived development traffic."""
from pathlib import Path
import tempfile
from concurrent.futures import ProcessPoolExecutor
from research.phase28.core import geometry,features
from research.phase27.audit import ROOT,digest,require,load,read,save,export,classify,trips

SOURCES = {37:ROOT/"runs/phase37-qvkiju0i",28:ROOT/"runs/phase28-wfmdief6"}
LIGHTS = ("J1","J2")
RULES = ("pressure","conflict","persistent","joint","dual","across","peer_conflict","peer_persistent","slowing","remember_peer")
LEADS = (120,90,60,30)


def alarms(x,y):
    persist = x["gap"]>=10 and x["long"]>=10
    return dict(peer_conflict=y["overlap"]>=10,peer_persistent=y["gap"]>=10 and y["long"]>=10,
        slowing=x["down"]>=18 and x["exits30"]<x["previous30"],pressure=x["down"]>=18,conflict=x["overlap"]>=10,
        persistent=persist,joint=persist and x["down"]>=18,
        dual=x["gap"]>=10 and y["gap"]>=10 and min(x["down"],y["down"])>=18,
        across=persist and x["phase"] in (0,2) and min(x["gap"],x["long"])>=x["age"]+4)


def remember(times,seconds,ttl=30):
    active = set(times)
    last = -ttl-1
    out = []
    for t in range(1,seconds):
        if t in active:
            last = t
        if t-last<=ttl:
            out.append(t)
    return out


def starts(times):
    return [t for i,t in enumerate(times) if not i or t-times[i-1]>1]


def scan(mon,sig,q,z,geo):
    rows = [None]
    dwell = {}
    total = [0]
    for t,m in enumerate(mon[:-1],1):
        s = sig[2*t+z]
        require(s["light"]==LIGHTS[z] and int(s["t"])==int(m["t"])==int(q[t-1]["end_s"])==t,"Clock")
        dwell = {k:dwell.get(k,0)+1 for k in m["occupants"].split()}
        overlap,long = features(dwell,*geo)
        total.append(total[-1]+int(m["flow"]))
        rows.append(dict(t=t,phase=int(s["previous"]),age=int(s["age_before"]),
            legal=s["legal"]=="hold|switch",action=s["applied"],gap=int(m["gap"]),
            down=int(q[t-1][("-E1_0" if z else "E1_0")]),overlap=overlap,long=long,
            previous30=total[max(t-30,0)]-total[max(t-60,0)],exits30=total[t]-total[max(t-30,0)]))
    return rows


def label(mon,geo):
    dwell = {}
    for m in mon:
        dwell = {k:dwell.get(k,0)+1 for k in m["occupants"].split()}
    overlap = features(dwell,*geo)[0]
    require(overlap>=300,"Missing persistent conflict")
    return len(mon)-overlap+1,len(mon)-max(dwell.values())+1


def window(rows,t):
    return [i for i in range(t-120,t-29) if i>=1 and i<len(rows)]


def describe(rows,other,t):
    out = dict(onset=t,phase=rows[t-1]["phase"],age=rows[t-1]["age"])
    for lead in LEADS:
        for key,data in (("",rows),("peer_",other)):
            for k in ("gap","down","overlap","exits30","legal"):
                out[f"{key}{k}_{lead}"] = data[t-lead][k]
    return out


def evaluate(rows,other,times,anchor):
    valid = window(rows,anchor)
    hits = [i for i in valid if i in times]
    legal = [i for i in hits if rows[i]["legal"]]
    return dict(lead=anchor-hits[0] if hits else None,
        legal_lead=anchor-legal[0] if legal else None,
        action=rows[legal[0]]["action"] if legal else None,
        peer_lead=next((anchor-i for i in hits if other[i]["legal"]),None),
        last_legal=anchor-legal[-1] if legal else None,first=min(times,default=None),prior=sum(i<anchor-120 for i in starts(sorted(times))),
        near=next((anchor-i for i in range(anchor-29,anchor) if i in times and rows[i]["legal"]),None))


def inspect(job):
    phase,obj = job
    path = SOURCES[phase]/obj["folder"]
    m = read(path/"manifest.json")
    trace = obj["trace"]
    require(all(digest(path/f)==h for f,h in (obj["hashes"]|m["inputs"]).items())
        and m["seed"]==trace+10000 and not m["collision_samples"] and not m["teleports"],"Evidence")
    q,sig = load(path/"queues.csv"),load(path/"signals.csv")
    raw = [load(path/j/"monitor.csv") for j in LIGHTS]
    require(len(q)==len(sig)//2==len(raw[0])==len(raw[1])==m["end_s"],"Length")
    geo = [geometry(path/"network2.net.xml",j) for j in LIGHTS]
    data = [scan(raw[z],sig,q,z,geo[z]) for z in range(2)]
    base = dict(panel=phase,trace=trace,duration=obj.get("arm",0),regime=obj.get("regime","surge"))
    records = {k:[] for k in ("events","controls","rates","timing","timeline")}
    last = max(float(r["arrival"]) for r in trips(path)) if m["unfinished"] else None
    for z,j in enumerate(LIGHTS):
        a,b = data[z],data[1-z]
        meta = dict(base,light=j)
        hits = {k:[] for k in RULES}
        for i in range(1,len(a)):
            for k,v in alarms(a[i],b[i]).items():
                if v:
                    hits[k].append(i)
        hits["remember_peer"] = remember(hits["peer_persistent"],len(a))
        if not m["unfinished"]:
            for k,ts in hits.items():
                legal = [i for i in ts if a[i]["legal"]]
                records["rates"].append(dict(meta,rule=k,seconds=len(a)-1,
                    alerts=len(starts(ts)),legal=len(starts(legal))))
            for r in a[1:]:
                if r["overlap"]!=10:
                    continue
                t = r["t"]-9
                if t<151 or t+120>=len(a):
                    continue
                if any(a[i]["overlap"]==0 and a[i]["gap"]==0 for i in range(t+10,t+121)):
                    records["controls"].append(dict(meta,**describe(a,b,t),
                        **{k:any(t-120<=i<=t-30 and a[i]["legal"] for i in ts) for k,ts in hits.items()},
                        **{"any_"+k:any(t-120<=i<=t-30 for i in ts) for k,ts in hits.items()}))
            continue
        kind,full = classify(raw[z],m["unfinished"],last)
        if kind!="gridlock":
            continue
        t,first = label(raw[z],geo[z])
        exit_t = len(raw[z])-int(raw[z][-1]["gap"])
        records["events"].append(dict(meta,**describe(a,b,t),first_stuck=first,last_exit=exit_t,
            full=full,choices=sum(a[i]["legal"] for i in window(a,t)),
            peer_choices=sum(b[i]["legal"] for i in window(a,t)),
            legal_times=" ".join(str(i) for i in window(a,t) if a[i]["legal"])))
        for i in range(t-120,t+61):
            records["timeline"].append(dict(meta,lead=t-i,**a[i],**{"peer_"+k:v for k,v in b[i].items()}))
        for k,ts in hits.items():
            for name,anchor in (("pair",t),("first",first),("full",full),("exit",exit_t)):
                records["timing"].append(dict(meta,rule=k,anchor=name,**evaluate(a,b,set(ts),anchor)))
    return records


def main():
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase39-"))
    print(dest,flush=True)
    jobs,hashes = [],{}
    for panel,src in SOURCES.items():
        h = digest(src/"results.json")
        require(h==read(src/"complete.json")["hashes"]["results.json"],"Source")
        hashes[panel] = h
        for o in read(src/"results.json"):
            if panel==37 and o["arm"]!=(5 if o["trace"]==1520 else 0):
                continue
            jobs.append((panel,o))
    require(len(jobs)==len({o["trace"] for p,o in jobs})==140,"Panel")
    save(dest/"plan.json",dict(code=digest(Path(__file__)),hashes=hashes,base="6331f1d",rules=RULES,
        selection="Phase 37 zero except 1520 +5, Phase 28 all. Case-enriched, no prevalence estimate."))
    outputs = {}
    with ProcessPoolExecutor(4) as pool:
        for n,batch in enumerate(pool.map(inspect,jobs),1):
            for k,v in batch.items():
                outputs.setdefault(k,[]).extend(v)
            if n%20==0:
                print(n,flush=True)
    require(len(outputs["events"])==6 and len(outputs["rates"])==135*2*len(RULES),"Outcomes")
    for k,v in outputs.items():
        export(dest/(k+".csv"),v)
    save(dest/"done.json",{k:digest(dest/(k+".csv")) for k in outputs})


if __name__=="__main__":
    main()
