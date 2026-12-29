"""Frozen Phase 14 replay. Continue A/C from 150, start D at zero."""
from collections import Counter
from pathlib import Path
import tempfile
import time

import torch

from research.baseline import digest
from research.ddqn import Agent,BATCH
from research.evaluate import save
from research.phase6.pilot import configure
from research.phase8.pilot import windows
from research.phase9.report import read_rows
from research.phase13.replay import inputs,checkpoint,anchors,RUN,SEEDS
from research.phase14.core import MeasuredTrace
from research.phase14.pilot import data_for,schedule,probe
from research.reporting.phase5 import export,require,read
from research.train import weights

OLD=RUN/"phase14-n0ywfxfo"
ARMS={"A":120,"C":240,"D":240}
MARKS=(150,250,350,450,500,600,750)
COPIES=(250,500,750)


def stream(state,size):
    rows=[]
    prefix=None
    for i in range(5):
        block,state=schedule(state,size)
        rows.extend(block)
        if i==0:
            prefix=state
    return rows,prefix,state


def restore(a,record,prefix):
    require(record["update"]==150 and record["rng"]==prefix,"Continuation RNG")
    require(all(torch.equal(t,record["target"][k]) for k,t in a.target.state_dict().items()),"Target")
    a.online.load_state_dict(record["online"],strict=True)
    a.optimizer=torch.optim.Adam(a.online.parameters(),lr=3e-4)
    a.optimizer.load_state_dict(record["optimizer"])
    require(all(float(d["step"])==150 for d in a.optimizer.state.values())
            and len(a.optimizer.state)==len(list(a.online.parameters())),"Adam state")
    a.rng.setstate(prefix)
    a.updates=150


def train(dest,arm,seed,j,initial,raw,states,draws,prefix,end,prior,out):
    label=dict(arm=arm,seed=seed,light=j)
    a=Agent(0)
    a.online.load_state_dict(initial["online"],strict=True)
    a.target.load_state_dict(initial["target"],strict=True)
    a.rng.setstate(initial["rng"])
    require(weights(a)==prior["initial"],"Initialization")
    if arm!="D":
        file=OLD/arm/f"{seed}-{j}-150.pt"
        old=prior[arm]
        require(digest(file)==old["sha"],"Snapshot")
        record=torch.load(file,map_location="cpu",weights_only=True)
        require(all(record[k]==v for k,v in label.items()),"Labels")
        restore(a,record,prefix)
        require(weights(a)==old["weights"],"Weights")
    items=list(windows(raw,ARMS[arm]))
    require(len(items)==len(raw),"Replay starts")
    a.replay.extend(items)
    ix={id(x):i for i,x in enumerate(items)}
    trace=None
    if arm=="C":
        trace=MeasuredTrace(a,120)
        trace.append(raw,items)
        trace.prepare()
    exposure=trace.exposure if trace else Counter()
    loss=a.loss

    def measured(batch):
        require([ix[id(x)] for x in batch]==draws[a.updates],"Sample drift")
        if trace is not None:
            return trace.loss(batch)
        exposure.update((x.action,x.seconds,False,x.successor is None,False) for x in batch)
        return loss(batch)

    a.loss=measured
    copies=[]
    a.target.register_load_state_dict_post_hook(lambda module,result: copies.append(a.updates))
    folder=dest/arm
    folder.mkdir(exist_ok=True)
    last=a.updates
    for step in range(last,751):
        if step>a.updates:
            value=a.update()
            out["loss"].append(dict(**label,update=step,loss=value))
            if step in COPIES:
                a.target.load_state_dict(a.online.state_dict())
                require(all(torch.equal(x,y) for x,y in zip(a.online.parameters(),a.target.parameters())),
                        "Copy failed")
        if step not in MARKS:
            continue
        if step==150:
            require(a.rng.getstate()==prefix,"Prefix")
        require(sum(exposure.values())==(step-last)*BATCH,"Missing draws")
        for (action,n,cut,terminal,extended),count in sorted(exposure.items()):
            require(n>=120 or terminal,"Early nonterminal")
            out["lengths"].append(dict(**label,through=step,action=action,seconds=n,
                              cut=int(cut),terminal=int(terminal),extended=int(extended),n=count))
        exposure.clear()
        last=step
        probe(a,states,label,step,out["scores"])
        file=folder/f"{seed}-{j}-{step}.pt"
        with file.open("xb") as fp:
            torch.save(dict(**label,update=step,online=a.online.state_dict(),target=a.target.state_dict(),
                            optimizer=a.optimizer.state_dict(),rng=a.rng.getstate()),fp)
        out["snapshots"].append(dict(**label,update=step,weights=weights(a),sha=digest(file)))
    require(a.rng.getstate()==end and a.updates==750 and tuple(copies)==COPIES,"Schedule")
    out["ledger"].append(dict(**label,initial=prior["initial"],continued=int(arm!="D"),
                              updates=750,copies=" ".join(map(str,copies)),final=weights(a)))


def main():
    configure()
    start=time.monotonic()
    dest=Path(tempfile.mkdtemp(dir=RUN,prefix="phase15-"))
    print(dest,flush=True)
    checks,records=inputs()
    bank=list(anchors())
    old=read(OLD/"plan.json")
    require(digest(OLD/"plan.json")==read(OLD/"complete.json")["plan"],"Prior plan")
    require(digest(Path(__file__).parents[1]/"phase14"/"core.py")==old["core"],"Trace logic")
    lookup={(x["seed"],x["light"]):x for x in old["inputs"]}
    snapshots={(r["arm"],r["seed"],r["light"]):r for r in read_rows(OLD/"snapshots.csv")
               if r["update"]==150}
    out={k:[] for k in ("scores","lengths","snapshots","loss","ledger")}
    for name in ("loss","lengths"):
        out[name]=[r for r in read_rows(OLD/(name+".csv")) if r["arm"] in ("A","C")]
    plan=dict(arms=ARMS,marks=MARKS,copies=COPIES,seeds=SEEDS,batch=BATCH,source=checks,
              prior=digest(OLD/"plan.json"),pilot=digest(Path(__file__)),inputs=[],
              primary="action changes on the Phase 9 matched traffic edits at fixed phase and age",
              secondary="variation on real states within junction, phase and age, Phase 12 hold rate")
    for seed in SEEDS:
        init=checkpoint(8,250,seed,15,checks)
        for j in ("J1","J2"):
            initial=init[j]
            raw,sha,before,_=data_for(records,seed,j,initial)
            rows=[r for r in bank if r[2]==seed and r[3]==j]
            prior=lookup[seed,j].copy()
            require((sha,before,len(raw),len(rows))==(prior["raw"],prior["initial"],prior["n"],24),
                    "Prior inputs")
            draws,prefix,end=stream(initial["rng"],len(raw))
            file=OLD/f"draws-{seed}-{j}.pt"
            require(digest(file)==prior["draws"] and
                    torch.load(file,weights_only=True,map_location="cpu").tolist()==draws[:150],"Draw prefix")
            file=dest/file.name
            torch.save(torch.tensor(draws),file)
            prior["full_draws"]=digest(file)
            for name in ("A","C"):
                prior[name]=snapshots[name,seed,j]
            plan["inputs"].append(prior)
            for arm in ARMS:
                train(dest,arm,seed,j,initial,raw,rows,draws,prefix,end,prior,out)
        print(seed,round(time.monotonic()-start,1),flush=True)
    for k,data in out.items():
        export(dest/(k+".csv"),data)
    save(dest/"plan.json",plan)
    save(dest/"complete.json",dict(seconds=time.monotonic()-start,plan=digest(dest/"plan.json")))
    print("Completed",dest)


if __name__=="__main__":
    main()
