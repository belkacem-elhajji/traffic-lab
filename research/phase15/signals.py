"""Identify constant free actions and exact timer replicas in frozen rollouts."""
from collections import defaultdict
from pathlib import Path
import sys
import tempfile

from research.baseline import digest
from research.phase8.minimum import trace
from research.phase9.report import read_rows
from research.phase15.validate import VALID,RUN
from research.reporting.phase5 import require,export,read


def summarize(steps):
    cells=defaultdict(set)
    for x in steps:
        s=x["state"]
        cells[int(s[12]),round(30*s[-1])].add(x["action"])
    return dict(n=len(steps),switches=sum(x["action"] for x in steps),
                varying_clocks=sum(len(x)>1 for x in cells.values()))


def main(src):
    dest=Path(tempfile.mkdtemp(dir=RUN,prefix="signals15-"))
    print(dest,flush=True)
    data=read_rows(src/"traffic.csv")
    fixed={r["trace"]:VALID/r["folder"] for r in data if r["method"]=="fixed30"}
    clocks={k:trace(path) for k,path in fixed.items()}
    digests={k:digest(path/"queues.csv") for k,path in fixed.items()}
    by_agent=defaultdict(list)
    rows=[]
    for r in data:
        if not r["seed"]:
            continue
        path=src/r["folder"]
        label=dict(arm=r["method"],seed=r["seed"],trace=r["trace"],regime=r["regime"])
        same=trace(path)==clocks[r["trace"]]
        queues=digest(path/"queues.csv")
        if same:
            require(queues==digests[r["trace"]],"Signals matched but queues differed")
        rows.append(dict(**label,same_fixed30=int(same),signals=digest(path/"signals.csv"),queues=queues))
        for j in ("J1","J2"):
            by_agent[r["method"],r["seed"],j].extend(read(path/(j+"-intervals.json")))
    require(len(rows)==180 and len(by_agent)==30,"Incomplete")
    export(dest/"replicas.csv",rows)
    export(dest/"actions.csv",[dict(arm=k,seed=s,light=j,**summarize(g)) for (k,s,j),g in by_agent.items()])


if __name__=="__main__":
    main(Path(sys.argv[1]))
