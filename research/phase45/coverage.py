"""Count exclusions on B trajectories and actual triggers on combined trajectories."""
from collections import Counter
from pathlib import Path
import tempfile
import sys
from research.phase45.pilot import ROOT,read,save,digest,require,candidate,gate
from research.phase40.audit import export
from research.phase45.offline import schedule


def classify(e,last):
    d,w = e["recent"],e["waiting"]
    if e["t"]<120:
        return "short"
    if e["t"]-last<120:
        return "cooldown"
    if not e["clear"]:
        return "side_queue"
    if sum(w[1:]):
        return "side_pending"
    strong = d[0]>=max(18,2*sum(d[1:]))
    backlog = w[0]>=10
    return ("both" if strong else "backlog") if backlog else ("demand" if strong else "weak")


def main(src):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="coverage45-"))
    print(dest)
    rows = []
    for r in read(src/"results.json"):
        if r["arm"] not in ("combined","B"):
            continue
        file = src/r["folder"]/"decisions.json"
        require(digest(file)==r["hashes"][file.name],"Decisions")
        route = src/r["route"]
        require(digest(route)==r["sha"],"Demand")
        side = [t for t,l in schedule(route).values() if l in ("-E2","-E3")]
        last = -120
        for e in read(file):
            if not candidate(e):
                continue
            t = e["t"]
            why = classify(e,last)
            trigger = why in ("both","demand","backlog")
            require(trigger==gate("combined",t,last,e),"Classification")
            changed = e["index"]!=e["model_index"]
            require(changed==(trigger and r["arm"]=="combined"),"Override")
            rows.append(dict(panel=r["panel"],arm=r["arm"],seed=r["model"],trace=r["trace"],
                t=t,reason=why,changed=int(changed),old_threshold=int(e["main_sum"]>=1440),
                pending=e["waiting"][0],side_pending=sum(e["waiting"][1:]),# Retrospective only, never provided to the controller.
                side_due_next30=sum(t<=u<t+30 for u in side),
                side_due_prev15=sum(t-15<=u<t for u in side),seconds=5*e["model_index"]))
            if changed:
                last = t
    export(dest/"coverage.csv",rows)
    for k in ("B","combined"):
        print(k,Counter((x["panel"],x["reason"]) for x in rows if x["arm"]==k))
    print(Counter((x["reason"],x["old_threshold"],x["t"]>=1500) for x in rows if x["changed"]))
    for field in ("side_due_next30","side_due_prev15"):
        print(field,Counter((x["t"]>=1500,x[field]>0) for x in rows if x["changed"]))
    save(dest/"coverage.json",dict(code=digest(Path(__file__)),source=digest(src/"complete.json"),
         data=digest(dest/"coverage.csv")))


if __name__=="__main__":
    main(Path(sys.argv[1]))
