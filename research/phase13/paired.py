"""Paired first-backup checks on fixed recorded continuations."""
from pathlib import Path
import tempfile
import time

import torch

from research.baseline import digest
from research.ddqn import GAMMA
from research.evaluate import save
from research.phase9.report import read_rows,grouped
from research.phase11.core import prefixes,cut,evaluate
from research.phase13.replay import DATA,VALID,RUN,MODELS,SEEDS,checkpoint,model,SOURCE
from research.reporting.phase5 import require,read,export


def constant(seconds,tail=0.,gamma=GAMMA):
    # Synthetic uniform cost of one per second. Vary only duration and continuation.
    return -sum(gamma**k for k in range(seconds))+gamma**seconds*tail


def compare(h,s):
    row={}
    for name,i,j in [("first",0,0),("hard",cut(h),cut(s)),("full",-1,-1)]:
        a,b=h[i],s[j]
        row.update({name+"_hold_s":a.seconds,name+"_switch_s":b.seconds,
                    name+"_reward_gap":b.reward-a.reward,name+"_gap":b.target-a.target,
                    name+"_constant":constant(b.seconds)-constant(a.seconds)})
    return row


def verify_initial():
    for s in SEEDS:
        for j in ("J1","J2"):
            sig=set()
            for v,folder in MODELS.items():
                for p in (250,1000):
                    manifest=next(x for x in folder.glob(f"train-{p}-{s}-*/manifest.json")
                                  if read(x)["seed"]==11015)
                    r=read(manifest)["adapter"][j]
                    sig.add((r["before"],r["replay_size"],digest(manifest.parent/(j+"-windows.json")),
                             digest(manifest.parent/(j+"-intervals.json"))))
            require(len(sig)==1,"Initial data mismatch")


@torch.inference_mode()
def main():
    start=time.monotonic()
    torch.set_num_threads(1)
    out=Path(tempfile.mkdtemp(dir=RUN,prefix="paired13-"))
    print(out,flush=True)
    verify_initial()
    records=read_rows(DATA/"arms.csv")
    checks={str((SOURCE/f"seed-{s}-ep-15.pt").relative_to(RUN)):sha
            for s,sha in read(MODELS[8]/"plan.json")["warm_hash"].items()}
    agents={}
    for s in SEEDS:
        data=checkpoint(8,250,s,15,checks)
        for j in ("J1","J2"):
            agents[s,j]=model(data[j])
    rows=[]
    for k,g in grouped(records,["version","period","seed","trace","regime","phase","light"]):
        j=k["light"]
        paths=[]
        for x in sorted(g,key=lambda x:x["action"]):
            raw=read(VALID/x["folder"]/(j+"-intervals.json"))[int(x["idx"]):]
            require(raw[0]["action"]==len(paths) and (not paths or initial==raw[0]["state"]),"Pair")
            initial=raw[0]["state"]
            paths.append(prefixes(raw))
        h,s=evaluate(agents[k["seed"],j],paths)
        require(h[0].seconds==1 and s[0].seconds==33,"Free decision")
        rows.append(dict(**k,**compare(h,s)))
    require(len(rows)==240,"Bank")
    export(out/"paired.csv",rows)
    save(out/"audit.json",dict(code=digest(Path(__file__)),seconds=time.monotonic()-start))


if __name__=="__main__":
    main()
