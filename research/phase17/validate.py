"""Frozen balanced policies against hash-matched Phase 15 controls."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import tempfile
import time
import sys

from research.baseline import digest
from research.evaluate import save
from research.gate import check
from research.phase6.pilot import configure
from research.phase9.report import read_rows
from research.phase12.audit import outcome
from research.phase12.decompose import service_deltas
from research.phase12.report import service, bootstrap
from research.phase15.validate import group, VALID, RUN, SEEDS
from research.reporting.phase5 import export, read, require, METRICS

ARCHIVE = RUN/"validation15-al99x1md"


def compare(rows):
    controls = {(r["seed"],r["trace"]):r for r in rows if r["method"]=="uniform"}
    for regime in ("all","light","directional","surge"):
        block = []
        for r in rows:
            if r["method"]!="balanced" or regime not in ("all",r["regime"]):
                continue
            b = controls[r["seed"],r["trace"]]
            block.append(dict(seed=r["seed"],trace=r["trace"],
                **{k:r[k]-b[k] if None not in (r[k],b[k]) else None for k in METRICS}))
        require(len(block)==(60 if regime=="all" else 20),"Pairs")
        fields = ["completion_pct","unfinished"] if any(x["unfinished"] for x in rows) else METRICS
        for line in bootstrap(block,fields):
            yield dict(regime=regime,**line)


def main(src):
    start = time.monotonic()
    configure()
    require(digest(src/"plan.json")==read(src/"complete.json")["plan"],"Training")
    folder = Path(tempfile.mkdtemp(dir=RUN,prefix="validation17-"))
    print(folder,flush=True)
    check(folder)
    lookup = {(r["arm"],r["seed"],r["light"]):r for r in read_rows(src/"snapshots.csv")
              if r["update"]==750}
    cases = read(VALID/"design.json")["cases"]
    prior = read_rows(ARCHIVE/"traffic.csv")
    refs = {r["trace"]:r["folder"] for r in prior if r["method"]=="fixed30"}
    rows = [r for r in prior if not r["seed"]]
    require(len(rows)==48 and len(refs)==12 and len(lookup)==20,"Coverage")
    with ProcessPoolExecutor(5,initializer=configure) as pool:
        jobs = [pool.submit(group,folder,src,"balanced",s,lookup,cases,refs) for s in SEEDS]
        for x in prior:
            if x["method"]!="A":
                continue
            path = ARCHIVE/x["folder"]
            r = read(path/"manifest.json")
            fixed = read(VALID/refs[x["trace"]]/"manifest.json")
            for k in ("scheduled","inputs","config","code","arguments","sumo","python","seed"):
                require(r[k]==fixed[k],"Unmatched control "+k)
            for j in ("J1","J2"):
                a = r["adapter"][j]
                require(a["before"]==a["after"]==lookup["uniform",x["seed"],j]["weights"]
                        and a["random_actions"]==a["epsilon_end"]==0,"Control drift")
            c = next(c for c in cases if c["trace"]==x["trace"])
            rows.append(dict(trace=x["trace"],regime=x["regime"],method="uniform",
                             seed=x["seed"],folder=x["folder"],**outcome(path,r,c)))
        for job in jobs:
            rows.extend(job.result())
    require(len(rows)==len({(r["method"],r["seed"],r["trace"]) for r in rows})==168,"Grid")
    export(folder/"traffic.csv",rows)
    export(folder/"service.csv",list(service(rows)))
    export(folder/"baselines.csv",list(service_deltas(rows)))
    export(folder/"effects.csv",list(compare(rows)))
    save(folder/"audit.json",dict(seconds=time.monotonic()-start,source=digest(src/"plan.json"),
                                  code=digest(Path(__file__)),archive=digest(ARCHIVE/"traffic.csv")))
    print("Verified",folder)


if __name__=="__main__":
    main(Path(sys.argv[1]))

