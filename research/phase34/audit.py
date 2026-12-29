"""Audit matched traffic interventions, including unchanged and failed pairs."""
from pathlib import Path
import tempfile
import time
import sys
import math
import numpy as np
from research.phase34 import collect
from research.phase34.collect import ARMS,TRACES,ROOT,study,cal,read,save,digest,require
from research.phase31.audit import verify_timing,load,trips,export,burden,classify,FIELDS,paired,interval


def check_actions(base,full,baseline,uncapped):
    a,b = [m["adapter"]["trigger"] for m in (baseline,uncapped)]
    sig = load(base/"signals.csv")
    q = load(base/"queues.csv")
    groups = cal.validate_network(base/"network2.net.xml")
    expected = None
    for s in sig:
        t,j = int(s["t"]),s["light"]
        if int(s["age_before"])!=30:
            continue
        if s["applied"]!="switch" and not (a and (a["t"],a["light"])==(t,j)):
            continue
        require(int(q[t-1]["end_s"])==t,"Pre-decision time")
        phase = int(s["previous"])
        if cal.score(groups,j,phase,q[t-1])>=34:
            expected = dict(t=t,light=j,phase=phase)
            break
    require(b==expected and a==(b if b and b["t"]<=2100 else None),"First eligible switch")
    late = bool(b and not a)
    if not late:
        verify_timing(base,full,uncapped,None)
        if b:
            i = 2*b["t"]+int(b["light"]=="J2")
            require(all(sig[i+2*d]["applied"]==("hold" if d<30 else "forced_switch")
                        for d in range(31)),"Shared extension")
    else:
        verify_timing(base,full,uncapped,(b["t"],b["light"]))
    return late


def inspect(src,c,objects):
    paths,manifests,rows = [],[],[]
    for arm,obj in zip(ARMS,objects,strict=True):
        require(all(obj[k]==v for k,v in c.items()) and obj["window"]==arm,"Assignment")
        path = src/arm/obj["folder"]
        require(all(digest(path/k)==h for k,h in obj["hashes"].items()),"Evidence")
        m = read(path/"manifest.json")
        paths.append(path)
        manifests.append(m)
        require(all(m[k]==manifests[0][k] for k in ("inputs","config","seed","sumo","arguments","scheduled","python"))
            and m["seed"]==10000+c["trace"] and digest(path/c["route"])==c["sha"]
            and not m["adapter"]["training"] and m["adapter"]["arm"]=="traffic","Panel")
        for j in ("J1","J2"):
            a = m["adapter"][j]
            require(a["before"]==a["after"]==manifests[0]["adapter"][j]["before"]
                    and a["epsilon_end"]==a["random_actions"]==0,"Frozen")
        fire = m["adapter"]["trigger"] or {}
        row = dict(trace=c["trace"],regime=c["regime"],window=arm,scheduled=m["scheduled"],
            light=fire.get("light"),t=fire.get("t"),failed=int(bool(m["unfinished"])),
            pending=m["scheduled"]-m["departed"],active=m["departed"]-m["arrived"],
            collisions=m["collision_samples"],teleports=m["teleports"],
            J1_onset=None,J2_onset=None)
        if row["failed"]:
            last = max(float(r["arrival"]) for r in trips(path))
            for j in ("J1","J2"):
                _,row[j+"_onset"] = classify(load(path/j/"monitor.csv"),m["unfinished"],last)
        row["gridlock"] = int(any(row[j+"_onset"] for j in ("J1","J2")))
        for k in FIELDS:
            row[k] = m.get(k)
        row["burden"] = burden(path,m)
        rows.append(row)
    late = check_actions(*paths,*manifests)
    for r in rows:
        r["late"] = late
    return rows


def effects(group):
    saved = sum(a["failed"] and not b["failed"] for a,b in group)
    harmed = sum(b["failed"] and not a["failed"] for a,b in group)
    discordant = saved+harmed
    p = min(1.,2*sum(math.comb(discordant,k) for k in range(min(saved,harmed)+1))/2**discordant)
    return dict(pairs=len(group),late=sum(b["late"] for a,b in group),rescued=saved,new_timeout=harmed,
                both_timeout=sum(a["failed"] and b["failed"] for a,b in group),exact_p=p)


def report(pairs):
    groups = {"all":pairs,"late":[x for x in pairs if x[1]["late"]]}
    for name in ("surge","directional","light"):
        groups[name] = [x for x in pairs if x[0]["regime"]==name]
        groups[name+"_late"] = [x for x in groups[name] if x[1]["late"]]
    for name,g in groups.items():
        if not g:
            continue
        for k in ("gridlock","failed",*FIELDS):
            v = [(a[k],b[k]) for a,b in g if a[k] is not None and b[k] is not None]
            if not v:
                continue
            delta = [b-a for a,b in v]
            avg,lo,hi = paired(delta)
            yield dict(group=name,metric=k,n=len(v),cutoff=np.mean([a for a,b in v]),
                full=np.mean([b for a,b in v]),difference=avg,low=lo,high=hi,
                lower=sum(x<0 for x in delta),higher=sum(x>0 for x in delta))


def main(src):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="audit34-"))
    print(dest,flush=True)
    plan = read(src/"protocol.json")
    require(plan["code"]==digest(Path(collect.__file__)) and plan["policy"]==digest(Path(study.__file__))
            and plan["pressure"]==digest(Path(cal.__file__)),"Frozen study")
    design = read(src/"design.json")
    require([c["trace"] for c in design]==list(TRACES) and all(c["threshold"]==34 and
        c["regime"]==collect.regime(c["trace"]) for c in design),"Design")
    records,pairs = [],[]
    start = time.monotonic()
    for c in design:
        objects = []
        for arm in ARMS:
            f = src/arm/f'{c["trace"]}-traffic.json'
            while not f.exists() or time.time()-f.stat().st_mtime<1:
                require(time.monotonic()-start<1800,"Incomplete")
                time.sleep(2)
            objects.append(dict(read(f),window=arm))
        records.extend(objects)
        rows = inspect(src,c,objects)
        export(dest/f'{c["trace"]}.csv',rows)
        pairs.append(rows)
    while not (src/"complete.json").exists():
        require(time.monotonic()-start<1800,"Completion")
        time.sleep(1)
    done = read(src/"complete.json")
    require(all(digest(src/k)==h for k,h in done["hashes"].items()) and
            records==read(src/"results.json"),"Integrity")
    export(dest/"runs.csv",[r for group in pairs for r in group])
    export(dest/"paired.csv",list(report(pairs)))
    save(dest/"audit.json",dict(code=digest(Path(__file__)),source=done,**effects(pairs),
        arms={arm:dict(extensions=sum(x[i]["t"] is not None for x in pairs),
            **{k:sum(x[i][k] for x in pairs) for k in ("failed","gridlock","unfinished","collisions","teleports")})
            for i,arm in enumerate(ARMS)}))


if __name__=="__main__":
    main(Path(sys.argv[1]))
