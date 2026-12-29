"""Reward decomposition on the unmodified own-policy branch histories."""
from collections import Counter
import csv
from pathlib import Path
import tempfile
import time
import xml.etree.ElementTree as ET

import numpy as np

from research.baseline import digest
from research.ddqn import GAMMA
from research.evaluate import save
from research.phase9.report import read_rows,grouped
from research.phase13.replay import DATA,VALID,RUN
from research.reporting.phase5 import export,read,require


def components(halted,pending,gamma=GAMMA):
    h,p=np.asarray(halted),np.asarray(pending)
    require(len(h)==len(p)>0 and min(h)>=0 and min(p)>=0,"Timeline")
    discount=gamma**np.arange(len(h))
    halted=-h*discount/100
    pending=-p*discount/100
    reward=halted+pending
    return dict(halted=halted.sum(),pending=pending.sum(),actual=reward.sum(),
                undiscounted=-(h+p).sum()/100,halt_only=-h.sum()/100,
                common33=reward[:33].sum(),common120=reward[:120].sum(),
                common600=reward[:600].sum())


def reconstruct(row,case):
    folder=VALID/row["folder"]
    r=read(folder/"manifest.json")
    t=int(row["t"])
    require(r["status"]=="ok" and r["seed"]==case["seed"] and
            digest(folder/case["route"])==case["sha"],"Pair")
    due=Counter(int(float(x.get("depart"))) for x in
                ET.parse(folder/case["route"]).findall("vehicle"))
    departed=Counter(int(float(x.get("depart"))) for x in
                     ET.parse(folder/"trips.xml").findall("tripinfo"))
    p=0
    halted,pending=[],[]
    with (folder/"queues.csv").open(newline="") as fp:
        for i,line in enumerate(csv.DictReader(fp)):
            p+=due[i]-departed[i]
            require(p>=0 and int(line.pop("end_s"))==i+1,"Clock")
            if i>=t:
                halted.append(sum(map(int,line.values())))
                pending.append(p)
    require(p==0 and len(halted)==r["end_s"]-t,"Clearance")
    result=components(halted,pending)
    n=int(row["seconds"])
    result["prefix"]=components(halted[:n],pending[:n])["actual"]
    for k in ("actual","prefix"):
        require(abs(result[k]-row[k])<1e-6,"Reward reconstruction")
    return result


def main():
    start=time.monotonic()
    dest=Path(tempfile.mkdtemp(dir=RUN,prefix="reward13-"))
    print(dest,flush=True)
    cases={c["trace"]:c for c in read(VALID/"design.json")["cases"]}
    rows=[]
    for key,g in grouped(read_rows(DATA/"arms.csv"),["version","period","seed","regime","trace","phase","light"]):
        h,s=sorted(g,key=lambda r:r["action"])
        require(h["t"]==s["t"] and h["greedy"]==s["greedy"] and h["action"]==0 and s["action"]==1,"Pair")
        left,right=[reconstruct(r,cases[key["trace"]]) for r in (h,s)]
        rows.append(dict(**key,greedy=h["greedy"],delay=s["mean_delay_s"]-h["mean_delay_s"],
                         **{k:right[k]-left[k] for k in left}))
    require(len(rows)==240,"Coverage")
    export(dest/"rewards.csv",rows)
    save(dest/"audit.json",dict(code=digest(Path(__file__)),seconds=time.monotonic()-start,
                                inputs=digest(DATA/"arms.csv")))
    print(dest)


if __name__=="__main__":
    main()
