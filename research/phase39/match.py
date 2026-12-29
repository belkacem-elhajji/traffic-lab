"""Descriptive event matching and false alarm exposure."""
import sys
import tempfile
from pathlib import Path
from statistics import median
from research.phase39 import diagnose as study
from research.phase39.diagnose import ROOT,load,read,digest,require,export,save,RULES,LEADS


def match(e,controls):
    choices = {}
    for c in controls:
        if c["regime"]!="surge" or any(e[k]!=c[k] for k in ("panel","light","phase")):
            continue
        dt = abs(int(c["onset"])-int(e["onset"]))
        age = abs(int(c["age"])-int(e["age"]))
        if dt<=300:
            choices.setdefault(c["trace"],[]).append(((age,dt,c["trace"],c["onset"]),c))
    return [c for _,c in sorted(min(v,key=lambda x:x[0]) for v in choices.values())[:10]]


def main(src):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="match39-"))
    print(dest,flush=True)
    require(read(src/"plan.json")["code"]==digest(Path(study.__file__)) and
        all(digest(src/(k+".csv"))==h for k,h in read(src/"done.json").items()),"Source")
    events,controls,rates,timing = [load(src/(k+".csv")) for k in ("events","controls","rates","timing")]
    matched,summary,profile = [],[],[]
    for e in events:
        subset = match(e,controls)
        require(len(subset)==10,"Controls")
        matched.extend(dict(case=e["trace"],**x) for x in subset)
        for lead in LEADS:
            row = dict(trace=e["trace"],light=e["light"],lead=lead)
            for k in ("gap","down","overlap","exits30","peer_gap","peer_down","peer_overlap","peer_exits30"):
                field = f"{k}_{lead}"
                vals = [int(x[field]) for x in subset]
                row[k] = int(e[field])
                row[k+"_median"] = median(vals)
                row[k+"_range"] = f"{min(vals)}..{max(vals)}"
            profile.append(row)
    for panel in ("37","28","all"):
        for rule in RULES:
            rows = [x for x in rates if x["rule"]==rule and (panel=="all" or x["panel"]==panel)]
            for regime in ("surge","all"):
                subset = [x for x in rows if regime=="all" or x["regime"]==regime]
                if panel=="28" and regime=="all":
                    continue
                hours = sum(int(x["seconds"]) for x in subset)/7200
                temp = [x for x in matched if panel=="all" or x["panel"]==panel]
                r = dict(panel=panel,exposure=regime,rule=rule,n=len(subset)//2,hours=hours,
                    matched=len(temp),any_temp=sum(x["any_"+rule]=="True" for x in temp),
                    legal_temp=sum(x[rule]=="True" for x in temp))
                for k in ("alerts","legal"):
                    r[k+"_traces"] = len({x["trace"] for x in subset if int(x[k])})
                    r[k+"_per_h"] = sum(int(x[k]) for x in subset)/hours
                for anchor in ("pair","first","exit","full"):
                    tests = [x for x in timing if x["rule"]==rule and x["anchor"]==anchor
                        and (panel=="all" or x["panel"]==panel)]
                    r[anchor+"_events"] = len(tests)
                    for key in ("lead","legal_lead","peer_lead","near"):
                        r[anchor+"_"+key] = sum(bool(x[key]) for x in tests)
                summary.append(r)
    export(dest/"summary.csv",summary)
    export(dest/"matches.csv",matched)
    export(dest/"profile.csv",profile)
    save(dest/"audit.json",dict(code=digest(Path(__file__)),source=digest(src/"done.json"),
        matched=len(matched),unique_controls=len({x["trace"] for x in matched})))


if __name__=="__main__":
    main(Path(sys.argv[1]))
