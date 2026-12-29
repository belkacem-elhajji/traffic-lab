"""Check saved exposure and traffic response at fixed phase and age."""
from collections import defaultdict
from pathlib import Path
import tempfile
import sys
import torch

from research.baseline import digest
from research.evaluate import save
from research.phase6.pilot import configure
from research.phase9.report import read_rows, paired
from research.phase9.sensitivity import margins
from research.phase15.report import bank, record
from research.phase15.signals import summarize
from research.phase17.validate import ARCHIVE, RUN
from research.reporting.phase5 import export, read, require
from research.ddqn import Agent
from research.train import weights


@torch.inference_mode()
def main(src, val):
    configure()
    dest = Path(tempfile.mkdtemp(dir=RUN,prefix="analysis17-"))
    print(dest,flush=True)
    require(digest(src/"plan.json")==read(val/"audit.json")["source"]==
            read(src/"complete.json")["plan"],"Pairing")
    data = bank()
    stats, details = [], []
    snapshots = read_rows(src/"snapshots.csv")
    require(len(snapshots)==140,"Snapshots")
    for x in snapshots:
        j,s,t,arm = x["light"],int(x["seed"]),int(x["update"]),x["arm"]
        file = src/arm/f"{s}-{j}-{t}.pt"
        require(digest(file)==x["sha"],"Snapshot")
        snap = torch.load(file,weights_only=True,map_location="cpu")
        a = Agent(0)
        a.online.load_state_dict(snap["online"])
        require(weights(a)==x["weights"] and snap["update"]==t,"Weights")
        rows = data[j]
        left,right = [margins(a,[r[k] for r in rows]) for k in (4,5)]
        record(rows,left,right,dict(arm=arm,seed=s,light=j,update=t),stats,details)
    export(dest/"networks.csv",stats)
    export(dest/"probes.csv",list(paired(details,["arm","update","probe"])))
    agents = defaultdict(list)
    pairs = defaultdict(dict)
    for r in read_rows(val/"traffic.csv"):
        if not r["seed"]:
            continue
        arm = r["method"]
        path = (ARCHIVE if arm=="uniform" else val)/r["folder"]
        for j in ("J1","J2"):
            agents[arm,r["seed"],j].extend(read(path/(j+"-intervals.json")))
        pairs[r["seed"],r["trace"]][arm] = (digest(path/"queues.csv"),r)
    export(dest/"actions.csv",[dict(arm=k,seed=s,light=j,**summarize(g))
                               for (k,s,j),g in agents.items()])
    diffs = []
    for (s,t),p in pairs.items():
        h,x = p["uniform"]
        k,y = p["balanced"]
        diffs.append(dict(seed=s,trace=t,regime=x["regime"],same_queues=int(h==k),
                          delay_delta=None if x["unfinished"] or y["unfinished"] else
                          y["mean_delay_s"]-x["mean_delay_s"]))
    export(dest/"pairs.csv",diffs)
    save(dest/"audit.json",dict(code=digest(Path(__file__)),traffic=digest(val/"traffic.csv"),
                               snapshots=digest(src/"snapshots.csv")))


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))

