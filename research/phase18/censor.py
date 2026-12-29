"""Audit fixed-time returns when at least one branch fails to clear."""
from collections import Counter
import csv
from pathlib import Path
import sys
import tempfile
import xml.etree.ElementTree as ET
import numpy as np

from research.baseline import digest
from research.evaluate import save
from research.phase13.replay import RUN
from research.phase18.core import scores
from research.reporting.phase5 import export, read, require


def ledger(path,route,r):
    due = Counter(int(float(x.get("depart"))) for x in ET.parse(path/route).findall("vehicle"))
    trips = ET.parse(path/"trips.xml").findall("tripinfo")
    entered = Counter(int(float(x.get("depart"))) for x in trips)
    done = Counter(int(float(x.get("arrival"))) for x in trips)
    with (path/"queues.csv").open(newline="") as fp:
        rows = list(csv.reader(fp))[1:]
    require(len(rows)==r["end_s"],"Duration")
    pending = np.cumsum([due[i]-entered[i] for i in range(len(rows))])
    outstanding = np.cumsum([due[i]-done[i+1] for i in range(len(rows))])
    require(pending.min()>=0 and pending[-1]==r["scheduled"]-r["departed"] and
            outstanding[-1]==r["unfinished"] and np.all(outstanding>=pending),"Final ledger")
    stopped = np.array([sum(map(int,x[1:])) for x in rows])
    return dict(queue=-(stopped+pending)/100,stopped=-stopped/100,outstanding=-outstanding/100)


def main(src):
    dest = Path(tempfile.mkdtemp(dir=RUN,prefix="censor18-"))
    print(dest)
    cases = {c["trace"]:c for c in read(src/"design.json")["cases"]}
    rows = []
    for block in read(src/"results.json"):
        for a in block["pairs"]:
            paths = [src/a[k] for k in ("hold","switch")]
            h,s = [read(p/"manifest.json") for p in paths]
            if not (h["unfinished"] or s["unfinished"]):
                continue
            values = []
            for p,r in zip(paths,(h,s)):
                require(r["end_s"]>=a["t"]+240,"Censored early")
                values.append(scores(ledger(p,cases[a["trace"]]["route"],r),a["t"]))
            rows.append(dict(trace=a["trace"],light=a["light"],phase=a["phase"],t=a["t"],
                hold_unfinished=h["unfinished"],switch_unfinished=s["unfinished"],
                **{k:values[1][k]-v for k,v in values[0].items() if not k.endswith("full")}))
    if rows:
        export(dest/"censored.csv",rows)
    save(dest/"audit.json",dict(code=digest(Path(__file__)),results=digest(src/"results.json"),n=len(rows)))


if __name__=="__main__":
    main(Path(sys.argv[1]))
