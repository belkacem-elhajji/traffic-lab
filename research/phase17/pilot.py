"""Matched 120 s Double DQN, uniform vs congestion-balanced replay."""
from collections import Counter
from pathlib import Path
import tempfile
import time
import torch

from research.baseline import digest
from research.ddqn import Agent, BATCH
from research.evaluate import save
from research.phase6.pilot import configure
from research.phase8.pilot import windows
from research.phase9.report import read_rows
from research.phase13.replay import inputs, checkpoint, RUN, SEEDS
from research.phase14.pilot import data_for
from research.phase15.pilot import stream, COPIES, MARKS
from research.phase17.replay import balanced, cell
from research.reporting.phase5 import export, require, read
from research.train import weights

OLD = RUN/"phase15-ndty5jdt"
ARMS = ("uniform","balanced")


def fit(folder, label, initial, items, orig, draws, prior, out):
    start = time.monotonic()
    a = Agent(0)
    a.online.load_state_dict(initial["online"])
    a.target.load_state_dict(initial["target"])
    a.rng.setstate(initial["rng"])
    require(weights(a)==prior["initial"] and a.optimizer is None,"Initialization")
    a.replay.extend(items)
    ix = {id(x):i for i,x in enumerate(items)}
    keys = [cell(x.state) for x in items]
    uniform = label["arm"]=="uniform"
    original_loss = a.loss
    counts = Counter()
    seen = Counter()
    copies = []
    a.target.register_load_state_dict_post_hook(lambda module,result: copies.append(a.updates))

    def checked(batch):
        ids = draws[a.updates]
        ref = orig[a.updates]
        require([ix[id(x)] for x in batch]==ref and len(set(ids))==BATCH,"Draw drift")
        busy = Counter((keys[i],items[i].action) for i in ids if keys[i] is not None)
        if not uniform:
            require(abs(busy.total()-sum(keys[i] is not None for i in ref))<=1,"Congestion")
            require(all(n==busy[k,1-v] for (k,v),n in busy.items()),"Action imbalance")
        counts.update(busy)
        seen.update(ids)
        return original_loss([items[i] for i in ids])

    a.loss = checked
    arm, s, j = label.values()
    dest = folder/arm
    dest.mkdir(exist_ok=True)
    file = dest/f"draws-{s}-{j}.pt"
    torch.save(torch.tensor(draws),file)
    draw_sha = digest(file)
    for t in range(1,751):
        loss = a.update()
        out["loss"].append(dict(**label,update=t,loss=loss))
        if t in COPIES:
            a.target.load_state_dict(a.online.state_dict())
        if t in MARKS:
            file = dest/f"{s}-{j}-{t}.pt"
            torch.save(dict(**label,update=t,online=a.online.state_dict(),target=a.target.state_dict(),
                            optimizer=a.optimizer.state_dict(),rng=a.rng.getstate()),file)
            out["snapshots"].append(dict(**label,update=t,weights=weights(a),sha=digest(file)))
    require(tuple(copies)==COPIES and seen.total()==96000,"Budget")
    require(not uniform or weights(a)==prior["final"],"Control failed to reproduce")
    hold = sum(n for (_,act),n in counts.items() if not act)
    out["ledger"].append(dict(**label,initial=prior["initial"],final=weights(a),draw_sha=draw_sha,
        updates=a.updates,copies=" ".join(map(str,copies)),total=seen.total(),unique=len(seen),
        busy_unique=sum(keys[i] is not None for i in seen),max_repeat=max(seen.values()),
        holds=hold,switches=counts.total()-hold,seconds=time.monotonic()-start))


def main():
    configure()
    start = time.monotonic()
    folder = Path(tempfile.mkdtemp(dir=RUN,prefix="phase17-"))
    print(folder,flush=True)
    checks,records = inputs()
    require(digest(OLD/"plan.json")==read(OLD/"complete.json")["plan"],"Prior plan")
    info = {(r["seed"],r["light"]):r for r in read(OLD/"plan.json")["inputs"]}
    ledger = {(r["seed"],r["light"]):r for r in read_rows(OLD/"ledger.csv") if r["arm"]=="A"}
    out = {k:[] for k in ("ledger","loss","snapshots")}
    save(folder/"plan.json",dict(base="732fd4a",source=checks,prior=digest(OLD/"plan.json"),
        code={p.name:digest(p) for p in Path(__file__).parent.glob("*.py")},
        arms=ARMS,seeds=SEEDS,batch=BATCH,updates=750,copies=COPIES,window=120,gamma=.995,
        primary="paired mean delay through clearance",validation=[2120,2131]))
    for seed in SEEDS:
        init = checkpoint(8,250,seed,15,checks)
        for j in ("J1","J2"):
            initial = init[j]
            raw,sha,before,_ = data_for(records,seed,j,initial)
            r = info[seed,j]
            require((sha,before,len(raw))==(r["raw"],r["initial"],r["n"]),"Replay")
            items = list(windows(raw,120))
            orig,_,_ = stream(initial["rng"],len(items))
            file = OLD/f"draws-{seed}-{j}.pt"
            require(digest(file)==r["full_draws"] and torch.load(file,weights_only=True).tolist()==orig,"Stream")
            alt = balanced(items,orig,seed*10+int(j[-1]))
            for arm,draws in zip(ARMS,(orig,alt)):
                fit(folder,dict(arm=arm,seed=seed,light=j),initial,items,orig,draws,ledger[seed,j],out)
        print(seed,round(time.monotonic()-start,1),flush=True)
    for k,data in out.items():
        export(folder/(k+".csv"),data)
    save(folder/"complete.json",dict(seconds=time.monotonic()-start,plan=digest(folder/"plan.json")))
    print("Completed",folder)


if __name__=="__main__":
    main()

