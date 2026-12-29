"""One known event. Descriptive screening only, no fitting."""
from pathlib import Path
import tempfile
import sys
import numpy as np
import torch
from research.phase25.audit import load
from research.phase26.collect import SOURCE,ROOT,read,save,export,require,digest
from research.phase19.audit import models
from research.phase9.sensitivity import margins

PREVENT = 1578


def rules(q,down,age,phase,gap,one,two,three):
    return dict(queue=q>=80,downstream=down>=25,both=q>=80 and down>=25,
        no_flow=q>=40 and phase in (0,2) and age>=15 and gap>=15,
        one_long=one>=15,two_long=two>=10,three_long=three>=10,
        stalled=q>=40 and gap>=15 and two>=10,
        persistent=q>=40 and gap>=30 and three>=30)


def onset(rows):
    # Retrospective label only. Earliest continuous final lane membership.
    final = set(rows[-1]["occupants"].split())
    require(len(final)==3,"Unexpected blockage")
    return 1+max(int(r["t"]) for r in rows if not final.issubset(r["occupants"].split()))


def branch(src,x,bank):
    path = SOURCE/x["source"]
    log = src/x["folder"]/"monitor.csv"
    require(digest(log)==x["sha"],"Sensors")
    mon = load(log)
    raw = read(path/"J1-intervals.json")
    sig = [v for v in load(path/"signals.csv") if v["light"]=="J1"]
    require(len(mon)==len(sig)==x["seconds"],"Alignment")
    onset_t = onset(mon) if x["unfinished"] else None
    tag = {k:x[k] for k in ("trace","policy","action","unfinished")}
    free = [int(s["t"]) for s in sig if s["legal"]=="hold|switch"]
    require(len(raw)<=len(free)<=len(raw)+int(bool(x["unfinished"])),"Free count")
    states = {t:z["state"] for t,z in zip(free,raw)}
    times = list(states)
    scores = {name:dict(zip(times,margins(bank[arm,seed,"J1"],list(states.values())).tolist()))
              for name,arm,seed in (("ref","15A",11),("alt","17balanced",37))}
    alarms,decisions,timeline = {},[],[]
    for s,m,qrow in zip(sig[1:],mon,load(path/"queues.csv")):
        t = int(s["t"])
        require(t==int(m["t"])==int(qrow["end_s"]),"Future observation")
        q = sum(int(qrow[k]) for k in ("-E1_0","E0_0","-E2_0","-E3_0"))
        down = int(qrow["E1_0"])
        age,phase = int(s["age_before"]),int(s["previous"])
        gap,one,two,three = [int(m[k]) for k in ("gap","first","second","third")]
        legal = s["legal"]=="hold|switch"
        rec = dict(**tag,t=t,q=q,down=down,age=age,phase=phase,gap=gap,one=one,two=two,three=three)
        if onset_t and 1450<=t<=1750:
            timeline.append(dict(**rec,legal=legal,occupants=m["occupants"]))
        if t in states:
            st = states[t]
            visible = [round(120*v) for v in st[2:12:3]]
            require(sum(round(v*40) for v in st[:12:3])==q and max(visible)==down and
                    age==30+round(st[-1]*30) and phase==(0 if st[12] else 2),"Agent input")
            decisions.append(dict(**rec,ref=scores["ref"][t],alt=scores["alt"][t],state=st))
        for key,hit in rules(q,down,age,phase,gap,one,two,three).items():
            a = alarms.setdefault(key,dict(**tag,rule=key,first=None,legal=None,seconds=0))
            if hit:
                a["seconds"] += 1
                if a["first"] is None:
                    a["first"] = t
                if legal and a["legal"] is None:
                    a["legal"] = t
    return list(alarms.values()),decisions,timeline,onset_t


def summarize(rows,start):
    for k in sorted({x["rule"] for x in rows}):
        g = [x for x in rows if x["rule"]==k]
        bad, = [x for x in g if x["unfinished"]]
        for mode in ("first","legal"):
            t = bad[mode]
            false = [x for x in g if not x["unfinished"] and x[mode] is not None]
            yield dict(rule=k,mode=mode,alarm=t,lead=start-t if t else None,
                       by_prevention=int(t is not None and t<=PREVENT),false_runs=len(false),
                       false_traces=len({x["trace"] for x in false if x["trace"]!=bad["trace"]}),
                       same_trace=sum(x["trace"]==bad["trace"] for x in false))


@torch.inference_mode()
def main(src):
    torch.set_num_threads(1)
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="audit26-"))
    print(dest,flush=True)
    data = read(src/"verified.json")
    require(data["code"]==digest(Path(__file__).with_name("collect.py")),"Collector")
    bank = models()
    alarms,decisions,timeline,events = [],[],[],[]
    for x in data["rows"]:
        a,d,t,event = branch(src,x,bank)
        alarms.extend(a)
        decisions.extend(d)
        timeline.extend(t)
        if event:
            events.append(event)
    start, = events
    bad = [x for x in decisions if x["unfinished"] and 1450<=x["t"]<=1700]
    good = [x for x in decisions if x["trace"]!=1408]
    nearest = []
    for x in bad:
        controls = [y for y in good if (y["phase"],y["age"])==(x["phase"],x["age"])]
        dist = np.linalg.norm(np.array([y["state"] for y in controls])-x["state"],axis=1)
        y = controls[int(dist.argmin())]
        nearest.append(dict(t=x["t"],distance=min(dist),trace=y["trace"],time=y["t"],
            policy=y["policy"],action=y["action"],ref=x["ref"],ref_control=y["ref"],
            alt=x["alt"],alt_control=y["alt"],q=x["q"],control_q=y["q"],
            down=x["down"],control_down=y["down"],gap=x["gap"],one=x["one"],two=x["two"],
            high_ref=sum(v["ref"]>=x["ref"] for v in controls),n=len(controls)))
    for name,rows in (("alarms",alarms),("timeline",timeline),("nearest",nearest),
                      ("summary",list(summarize(alarms,start))),("decisions",decisions)):
        export(dest/(name+".csv"),rows)
    save(dest/"audit.json",dict(onset=start,verified=digest(src/"verified.json"),
        code=digest(Path(__file__)),runs=len(data["rows"]),choices=len(decisions),seconds=data["wall"]))


if __name__=="__main__":
    main(Path(sys.argv[1]))
