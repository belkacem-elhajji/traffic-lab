"""What can be hidden behind the same local observation at decision time?"""
import csv
import tempfile
from pathlib import Path
import sys

from research.phase7.branches import SOURCE
from research.phase9.exploration import costs
from research.phase9.report import read_rows,grouped
from research.phase9.sensitivity import SRC
from research.phase13.replay import RUN
from research.reporting.phase5 import require,read,export


def main(src):
    dest=Path(tempfile.mkdtemp(dir=RUN,prefix="hidden16-"))
    print(dest,flush=True)
    records={}
    for folder,pattern in ((SOURCE,"train-0-*/manifest.json"),(SRC,"train-250-*/manifest.json")):
        for path in folder.glob(pattern):
            r=read(path)
            ep=r["seed"]-10999
            if ep<=16:
                records[int(r["policy"].split("-")[2]),ep]=path.parent
    require(len(records)==80,"Training manifests")
    log=read_rows(src/"training.csv")
    plan=read(SRC/"plan.json")
    for key,g in grouped(log,["seed","episode"]):
        s,e=int(key["seed"]),int(key["episode"])
        path=records[s,e]
        timeline=costs(path,plan["cases"][e-1]["route"])
        with (path/"queues.csv").open(newline="") as fp:
            queues=[sum(map(int,row[1:])) for row in list(csv.reader(fp))[1:]]
        for _,rows in grouped(g,["light"]):
            t=30
            for x in rows:
                # The last completed second supplies the action observation.
                x["clock"]=t
                x["pending"]=round(-100*timeline[t-1])-queues[t-1]
                x["remote"]=queues[t-1]-sum(map(int,x["state"].split()[::3]))
                require(min(x["pending"],x["remote"])>=0,"Hidden variables")
                if x["seconds"]==1:
                    require(abs(timeline[t]-x["initial"])<1e-6,"Timing")
                t+=int(x["seconds"])
            require(t==len(timeline),"Episode")
    results=[]
    for key,g in grouped(log,["seed","light","phase","age","state"]):
        if len(g)<2:
            continue
        def spread(k):
            return max(x[k] for x in g)-min(x[k] for x in g)
        results.append(dict(**key,n=len(g),remote=spread("remote"),pending=spread("pending"),
                            time=spread("clock"),actions=len({x["action"] for x in g})))
    export(dest/"hidden.csv",results)
    print(len(results),sum(x["remote"]>0 for x in results),sum(x["pending"]>0 for x in results),
          sum(x["remote"]+x["pending"]>0 for x in results))


if __name__=="__main__":
    main(Path(sys.argv[1]))
