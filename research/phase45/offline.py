"""Reconstruct counters at each archived guard decision using past observations only."""
from pathlib import Path
import tempfile
from bisect import bisect_left
import xml.etree.ElementTree as ET
from research.phase44.audit import ROOT,digest,require,load,read,save,export,trips

OLD = ROOT/"runs/phase44-_u7lv63x"
LANES = ("E0","-E2","-E3")


def schedule(route):
    return {v.get("id"):(int(v.get("depart")),v.find("route").get("edges").split()[0])
            for v in ET.parse(route).findall("vehicle")}


def reconstruct(path,route):
    due = schedule(path/route)
    entered = {x["id"]:float(x["depart"]) for x in trips(path) if float(x["depart"])>=0}
    starts = [sorted(d for d,l in due.values() if l==k) for k in LANES]
    entries = [sorted(d for i,d in entered.items() if due[i][1]==k) for k in LANES]
    def at(t):
        recent = [bisect_left(x,t)-bisect_left(x,t-120) for x in starts]
        waiting = [bisect_left(x,t)-bisect_left(y,t) for x,y in zip(starts,entries)]
        return recent,waiting
    return at


def main():
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="offline45-"))
    print(dest,flush=True)
    require(digest(OLD/"results.json")==read(OLD/"complete.json")["hashes"]["results.json"],"Source")
    reasons = {(int(r["trace"]),int(r["seed"]),int(r["t"])):r["reason"]
               for r in load(ROOT/"results/phase44/activity.csv")}
    rows = []
    for r in read(OLD/"results.json"):
        if r["arm"]!="guard":
            continue
        path = OLD/r["folder"]
        require(all(digest(path/f)==r["hashes"][f] for f in ("trips.xml","decisions.json")) and
                digest(path/r["route"])==r["sha"],"Evidence")
        at = reconstruct(path,r["route"])
        for e in read(path/"decisions.json"):
            key = r["trace"],r["model"],e["t"]
            if e["light"]!="J1" or key not in reasons:
                continue
            d,w = at(e["t"])
            rows.append(dict(panel=r["panel"],trace=r["trace"],seed=r["model"],t=e["t"],reason=reasons[key],
                main_due=d[0],side_due=sum(d[1:]),main_pending=w[0],side_pending=sum(w[1:])))
    require(len(rows)==len(reasons),"Coverage")
    export(dest/"history.csv",rows)
    save(dest/"offline.json",dict(code=digest(Path(__file__)),source=digest(OLD/"results.json")))


if __name__=="__main__":
    main()
