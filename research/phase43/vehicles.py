"""Descriptive matched vehicle changes, with incomplete pairs retained separately."""
from pathlib import Path
from statistics import mean
import sys
import tempfile
from research.phase43.audit import ROOT,load,read,digest,require,export,save,trips,SEEDS,TRACES,p95


def differences(before,after):
    require(before.keys()==after.keys(),"Vehicle identities")
    changes = [after[i]-before[i] for i in before if before[i] is not None and after[i] is not None]
    return dict(n=len(before),both=len(changes),slower=sum(x>0 for x in changes),
        over60=sum(x>60 for x in changes),saved60=sum(x< -60 for x in changes),
        mean=mean(changes) if changes else None,p95=p95(changes) if changes else None,
        largest=max(changes,default=None))


def main(src,audit):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="vehicles43-"))
    print(dest,flush=True)
    meta = read(audit/"audit.json")
    require(digest(src/"complete.json")==meta["source"] and
            digest(audit/"runs.csv")==meta["hashes"]["runs.csv"],"Source")
    rows = {(int(r["trace"]),int(r["seed"]),r["arm"]):r for r in load(audit/"runs.csv")}
    jobs = {o["folder"]:o for o in read(src/"results.json")}
    import xml.etree.ElementTree as ET
    records = []
    for t in TRACES:
        for s in SEEDS:
            matched = []
            for k in ("B","target"):
                r = rows[t,s,k]
                path = src/r["folder"]
                obj = jobs[path.name]
                require(digest(path/"trips.xml")==obj["hashes"]["trips.xml"] and
                    digest(path/obj["route"])==obj["sha"],"Evidence")
                origins = {v.get("id"):v.find("route").get("edges").split()[0]
                           for v in ET.parse(path/obj["route"]).findall("vehicle")}
                costs = {x["id"]:float(x["timeLoss"])+float(x["departDelay"]) for x in trips(path)
                         if float(x["arrival"])>=0}
                matched.append({l:{i:costs.get(i) for i in origins if origins[i]==l} for l in ("-E2","-E3")})
            for l in matched[0]:
                records.append(dict(trace=t,seed=s,panel=r["panel"],origin=l,
                    complete=all(rows[t,s,k]["failed"]=="0" for k in ("B","target")),
                    **differences(matched[0][l],matched[1][l])))
    export(dest/"vehicles.csv",records)
    save(dest/"check.json",dict(code=digest(Path(__file__)),source=meta["source"]))


if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]))
