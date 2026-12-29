"""Change one decision from each archived Phase 15 trajectory, then resume its policy."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import tempfile
import time
import torch

from research.baseline import digest
from research.evaluate import evaluate,save
from research.gate import check
from research.phase6.pilot import configure
from research.phase7.branches import prefix
from research.phase9.report import read_rows
from research.phase12.pilot import Probe
from research.phase13.replay import VALID
from research.phase15.pilot import RUN,ARMS,SEEDS
from research.reporting.phase5 import require,read
from research.train import Pair,LIMIT,timeout_only,weights
from research.verify_replay import verify_intervals

TRAIN=RUN/"phase15-ndty5jdt"
ARCHIVE=RUN/"validation15-al99x1md"


class Opposite(Probe):
    def choose(self,j,state,request):
        prior=self.change
        action=super().choose(j,state,request)
        if prior is None and self.change is not None:
            return 1-self.change["greedy"]
        return action


def group(folder,arm,seed,lookup,cases,refs):
    pair=Pair(seed)
    for j,a in pair.agents.items():
        path=TRAIN/arm/f"{seed}-{j}-750.pt"
        record=lookup[arm,seed,j]
        require(digest(path)==record["sha"],"Snapshot")
        snap=torch.load(path,weights_only=True,map_location="cpu")
        a.online.load_state_dict(snap["online"],strict=True)
        a.online.requires_grad_(False)
        a.updates=snap["update"]
        require(weights(a)==record["weights"] and a.updates==750,"Weight mismatch")
    rows=[]
    for c in cases:
        require(2120<=c["trace"]<=2131,"Split")
        route=VALID/c["route"]
        require(digest(route)==c["sha"],"Demand")
        trial=Opposite(route,pair,"validation",0,250)
        trial.case,trial.action=c,0
        trial.policy_name=f"flip-{arm}-{seed}"
        r=evaluate(folder,route,c["seed"],trial.policy_name,LIMIT,trial)
        require(r["status"]=="ok" or timeout_only(r),"Unexpected failure")
        base=ARCHIVE/refs[arm,seed,c["trace"]]
        path=folder/r["folder"]
        prior=read(base/"manifest.json")
        for field in ("scheduled","inputs","config","code","arguments","sumo","python","seed"):
            require(r[field]==prior[field],"Unpaired "+field)
        for j,a in pair.agents.items():
            x=r["adapter"][j]
            require(x["before"]==x["after"]==weights(a)==prior["adapter"][j]["before"] and
                    x["random_actions"]==x["epsilon_end"]==0,"Policy drift")
        if r["status"]=="ok":
            verify_intervals(path,r)
        change=r["adapter"]["change"]
        for name,n in (("signals.csv",2*change["t"]),("queues.csv",change["t"])):
            require(prefix(base/name,n)==prefix(path/name,n),"History")
        j=c["light"]
        h,s=[read(f/(j+"-intervals.json"))[change["idx"]] for f in (base,path)]
        require(h["state"]==s["state"] and h["action"]==change["greedy"]==1-s["action"]
                and sorted([h["seconds"],s["seconds"]])==[1,33],"Branches")
        rows.append(dict(arm=arm,seed=seed,trace=c["trace"],regime=c["regime"],light=j,phase=c["phase"],
                         **change,original=base.name,opposite=path.name))
    return rows


def main():
    start=time.monotonic()
    configure()
    require(digest(TRAIN/"plan.json")==read(ARCHIVE/"audit.json")["source"],"Plan")
    folder=Path(tempfile.mkdtemp(dir=RUN,prefix="own16-"))
    print(folder,flush=True)
    check(folder)
    lookup={(r["arm"],r["seed"],r["light"]):r for r in read_rows(TRAIN/"snapshots.csv")
            if r["update"]==750}
    cases=read(VALID/"design.json")["cases"]
    refs={(x["method"],x["seed"],x["trace"]):x["folder"] for x in read_rows(ARCHIVE/"traffic.csv")
          if x["seed"]}
    require(len(refs)==180 and len(lookup)==30,"Coverage")
    with ProcessPoolExecutor(5,initializer=configure) as pool:
        jobs=[pool.submit(group,folder,arm,s,lookup,cases,refs) for s in SEEDS for arm in ARMS]
        rows=[x for job in jobs for x in job.result()]
    require(len(rows)==180,"Grid")
    save(folder/"pairs.json",rows)
    save(folder/"complete.json",dict(seconds=time.monotonic()-start,source=digest(TRAIN/"plan.json"),
                                     code=digest(Path(__file__))))
    print("Verified",folder)


if __name__=="__main__":
    main()
