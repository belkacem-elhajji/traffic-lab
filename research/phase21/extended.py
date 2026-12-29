"""Check the expanded horizon grid independently of the original selection."""
from pathlib import Path
import tempfile
import time
import sys
import numpy as np
from research.baseline import digest
from research.evaluate import save
from research.phase9.report import read_rows
from research.phase18.censor import ledger
from research.phase21.score import SIM,SRC,RUN,SECONDS,evaluate,windows
from research.reporting.phase5 import require,read,export


def expand(raw,length,complete):
    ends = windows(raw,length,complete)
    times = np.cumsum([x["seconds"] for x in raw])
    for n in (1200,1800):
        require(complete or times[-1]>=n,"Unobserved")
        ends["fixed",n] = min(length,n)
        ends["legal",n] = int(times[np.searchsorted(times,min(length,n))])
    return ends


def main(src):
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=RUN,prefix="expanded21-"))
    print(dest,flush=True)
    require(digest(src/"scores.csv")==read(src/"complete.json")["scores"],"Original scoring")
    rows = read_rows(src/"scores.csv")
    cases = {c["trace"]:c for c in read(SRC/"design.json")["cases"]}
    anchors = {y["folder"]:(x["anchor"],y["manifest"])
               for x in read(SIM/"results.json") for y in x["histories"]}
    for name,(x,sha) in anchors.items():
        path = SIM/name
        r = read(path/"manifest.json")
        require(digest(path/"manifest.json")==sha,"Manifest")
        raw = read(path/(x["light"]+"-intervals.json"))[x["idx"]:]
        ends = expand(raw,r["end_s"]-x["t"],not r["unfinished"])
        per = ledger(path,cases[x["trace"]]["route"],r)
        extra = {k:v for k,v in ends.items() if k[1]>max(SECONDS)}
        rows.extend(dict(folder=name,**z) for z in evaluate(per,x["t"],extra))
    export(dest/"scores.csv",rows)
    save(dest/"design.json",dict(code=digest(Path(__file__)),exploratory=True,
        original=digest(src/"scores.csv"),added=[1200,1800]))
    save(dest/"complete.json",dict(seconds=time.monotonic()-start,scores=digest(dest/"scores.csv"),
                                   design=digest(dest/"design.json"),rows=len(rows)))


if __name__=="__main__":
    main(Path(sys.argv[1]))
