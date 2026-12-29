"""150 updates only, on identical immutable replay starts, no new traffic."""
from collections import Counter
from pathlib import Path
import random
import tempfile
import time

import torch

from research.baseline import digest
from research.ddqn import Agent,Transition,BATCH
from research.evaluate import save
from research.phase6.pilot import configure
from research.phase8.pilot import windows
from research.phase9.sensitivity import margins
from research.phase13.replay import inputs,checkpoint,anchors,RUN,SEEDS
from research.phase14.core import MeasuredTrace
from research.reporting.phase5 import export,require,read
from research.train import weights

ARMS={"A":(120,None),"B":(120,0),"C":(240,120)}
MARKS=(0,1,10,25,50,100,150)


def data_for(records,seed,j,initial):
    warm=[Transition(*x) for x in initial["replay"]]
    require(sum(x.successor is None for x in warm)==15 and initial["optimizer"] is None
            and initial["updates"]==0 and len(warm)>=2048,"Prefix")
    hashes=set()
    expected={}
    for v in (8,10):
        for p in (250,1000):
            r,path=records[v,p,seed,16]
            file=path/(j+"-intervals.json")
            hashes.add((digest(file),r["adapter"][j]["before"],r["adapter"][j]["replay_size"]))
            ledger=read(path/"learning.json")["agents"][j]
            require(ledger["copies"]==[] and ledger["updates"]==150,"Target schedule")
            require(expected.setdefault(v,ledger["after"])==ledger["after"],"Prior schedule drift")
    require(len(hashes)==1,"Input mismatch")
    raw=warm+[Transition(tuple(x["state"]),x["action"],x["reward"],x["seconds"],
                         tuple(x["successor"]) if x["successor"] is not None else None)
              for x in read(file)]
    sha,before,size=hashes.pop()
    require(len(raw)==size and raw[-1].successor is None,"Censored replay")
    return raw,sha,before,expected


def schedule(state,n):
    rng=random.Random()
    rng.setstate(state)
    return [rng.sample(range(n),BATCH) for _ in range(150)],rng.getstate()


@torch.no_grad()
def probe(a,rows,label,step,scores):
    q=a.online(torch.tensor([r[-1] for r in rows],dtype=torch.float32))
    gaps=margins(a,[r[-1] for r in rows])
    for i,(origin,period,s,j,regime,phase,t,_,_) in enumerate(rows):
        scores.append(dict(**label,update=step,origin=origin,period=period,regime=regime,
                           phase=phase,trace=t,hold=float(q[i,0]),switch=float(q[i,1]),
                           gap=float(gaps[i]),held=int(gaps[i]<=0)))


def train_one(dest,arm,seed,j,initial,raw,before,expected,draws,state,rows,tables):
    cap,floor=ARMS[arm]
    label=dict(arm=arm,seed=seed,light=j)
    a=Agent(0)
    a.online.load_state_dict(initial["online"],strict=True)
    a.target.load_state_dict(initial["target"],strict=True)
    a.rng.setstate(initial["rng"])
    require(weights(a)==before and all(torch.equal(x,y) for x,y in
            zip(a.online.parameters(),a.target.parameters())),"Initialization")
    items=list(windows(raw,cap))
    require(len(items)==len(raw),"Window count")
    a.replay.extend(items)
    trace=None
    if floor is not None:
        trace=MeasuredTrace(a,floor)
        trace.append(raw,items)
        trace.prepare()
    index={id(x):i for i,x in enumerate(items)}
    exposure=trace.exposure if trace else Counter()
    original=a.loss

    def measured(batch):
        require([index[id(x)] for x in batch]==draws[a.updates],"Different samples")
        if trace:
            return trace.loss(batch)
        exposure.update((x.action,x.seconds,False,x.successor is None,False) for x in batch)
        return original(batch)

    a.loss=measured
    path=dest/arm
    path.mkdir(exist_ok=True)
    for step in range(151):
        if step:
            value=a.update()
            tables["loss"].append(dict(**label,update=step,loss=value))
        if step in MARKS:
            probe(a,rows,label,step,tables["scores"])
            if step:
                require(sum(exposure.values())==(step-MARKS[MARKS.index(step)-1])*BATCH,"Exposure")
                for (action,seconds,cut,terminal,extended),n in sorted(exposure.items()):
                    require(arm=="B" or seconds>=120 or terminal,"Early stop")
                    tables["lengths"].append(dict(**label,through=step,action=action,seconds=seconds,
                              cut=int(cut),terminal=int(terminal),extended=int(extended),n=n))
                exposure.clear()
            file=path/f"{seed}-{j}-{step}.pt"
            with file.open("xb") as fp:
                torch.save(dict(**label,update=step,online=a.online.state_dict(),
                                target=a.target.state_dict(),optimizer=a.optimizer.state_dict()
                                if step else None,rng=a.rng.getstate()),fp)
            tables["snapshots"].append(dict(**label,update=step,weights=weights(a),sha=digest(file)))
    require(a.rng.getstate()==state and a.updates==150 and all(torch.equal(t,initial["target"][k])
            for k,t in a.target.state_dict().items()),"Budget or target")
    ref=expected.get({"A":8,"B":10}.get(arm))
    tables["matches"].append(dict(**label,prior=ref,actual=weights(a),match=None if not ref else
                                  int(ref==weights(a))))


def main():
    configure()
    start=time.monotonic()
    dest=Path(tempfile.mkdtemp(dir=RUN,prefix="phase14-"))
    print(dest,flush=True)
    checks,records=inputs()
    bank=list(anchors())
    require(len(bank)==240,"Bank")
    plan=dict(arms=ARMS,marks=MARKS,seeds=SEEDS,batch=BATCH,source=checks,
              driver=digest(Path(__file__)),core=digest(Path(__file__).with_name("core.py")),
              inputs=[],metric="age-30 hold share and switch minus hold on Phase 12 fixed bank")
    tables={k:[] for k in ("scores","lengths","snapshots","matches","loss")}
    for seed in SEEDS:
        prefix=checkpoint(8,250,seed,15,checks)
        for j in ("J1","J2"):
            initial=prefix[j]
            raw,sha,before,expected=data_for(records,seed,j,initial)
            rows=[r for r in bank if r[2]==seed and r[3]==j]
            require(len(rows)==24,"Missing bank states")
            draws,state=schedule(initial["rng"],len(raw))
            file=dest/f"draws-{seed}-{j}.pt"
            torch.save(torch.tensor(draws),file)
            plan["inputs"].append(dict(seed=seed,light=j,raw=sha,initial=before,n=len(raw),
                                       draws=digest(file)))
            for arm in ARMS:
                train_one(dest,arm,seed,j,initial,raw,before,expected,draws,state,rows,tables)
        print(seed,round(time.monotonic()-start,1),flush=True)
    for k,data in tables.items():
        export(dest/(k+".csv"),data)
    save(dest/"plan.json",plan)
    hits=sum(x["match"] or 0 for x in tables["matches"])
    save(dest/"complete.json",dict(seconds=time.monotonic()-start,matches=hits,
                                  plan=digest(dest/"plan.json")))
    print("Prior matches",hits,"of 20")


if __name__=="__main__":
    main()
