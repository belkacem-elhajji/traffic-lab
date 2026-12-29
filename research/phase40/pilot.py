"""Bounded five-seed campaign with fresh initialization and fixed validation."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
import tempfile
import time
import torch
from research.phase40 import agent as a
from research.phase6.pilot import configure
from research.train import SEEDS,LIMIT,timeout_only,weights
from research.reporting.phase5 import require,read
from research.evaluate import evaluate,save
from research.baseline import ROOT,digest
from research.gate import check
from research.demand import generate,REGIMES

BASE = ("fixed30","scripted","actuated","pressure")
EPISODES = 30


def epsilon(i):
    return max(.1,1-.9*(i-1)/23)


def checkpoint(dest,agent,seed,ep,plan):
    file = dest/f"seed{seed}-{ep}.pt"
    torch.save(dict(seed=seed,episode=ep,fields=a.FIELDS,actions=a.ACTIONS,plan=digest(plan),
        online=agent.online.state_dict(),target=agent.target.state_dict(),updates=agent.updates,
        optimizer=agent.opt.state_dict(),rng=agent.rng.getstate(),memory=agent.memory),file)
    data = torch.load(file,weights_only=True,map_location="cpu")
    require(data["fields"]==a.FIELDS and data["actions"]==a.ACTIONS,"Schema")
    before = weights(agent)
    agent.online.load_state_dict(data["online"],strict=True)
    require(before==weights(agent),"Checkpoint")
    return digest(file)


def worker(dest,seed,deadline):
    configure()
    plan = dest/"plan.json"
    cases = read(plan)["cases"]
    model = a.Agent(seed) if seed in SEEDS else None
    snapshots,rows = {},[]
    if model:
        snapshots[0] = checkpoint(dest,model,seed,0,plan)
    for c in cases:
        train = c["split"]=="train"
        if not model and train:
            continue
        require(time.monotonic()<deadline,"Time guard")
        route = dest/c["route"]
        require(digest(route)==c["sha"],"Demand")
        name = f"ddqn{seed}" if model else seed
        ep = c["episode"]
        adapter = a.Policy(name,model,route,epsilon(ep) if train else 0) if model else (
            a.Fixed() if seed=="fixed30" else None)
        r = evaluate(dest,route,c["trace"]+10000,name,LIMIT,adapter)
        require(r["status"]=="ok" or timeout_only(r),str(r.get("error")))
        path = dest/r["folder"]
        files = ["manifest.json","queues.csv","signals.csv","trips.xml"]
        row = dict(**c,policy=name,folder=r["folder"],unfinished=r["unfinished"])
        if model:
            files.append("decisions.json")
            if train:
                row["loss"] = model.fit(adapter.batch)
                if ep%10==0:
                    snapshots[ep] = checkpoint(dest,model,seed,ep,plan)
            row.update(after=weights(model),updates=model.updates)
        row["hashes"] = {f:digest(path/f) for f in files}
        rows.append(row)
        save(dest/f"{name}-{c['trace']}.json",row)
    result = dict(seed=seed,snapshots=snapshots,rows=rows)
    save(dest/f"{seed}-done.json",result)
    return result


def main():
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase40-"))
    print(dest,flush=True)
    cases = []
    for split,first,n in (("train",1100,EPISODES),("validation",2600,12)):
        for i in range(n):
            regime = REGIMES[i%3]
            route,h = generate(dest,regime,first+i,split)
            cases.append(dict(split=split,episode=i+1,trace=first+i,regime=regime,route=route.name,sha=h))
    require(len({c["sha"] for c in cases})==42,"Route reuse")
    save(dest/"plan.json",dict(cases=cases,base="eb42463",seeds=SEEDS,baselines=BASE,
        code={f.name:digest(f) for f in (Path(__file__),Path(a.__file__))},torch=str(torch.__version__),
        fields=a.FIELDS,actions=a.ACTIONS,updates=a.UPDATES,sync=a.SYNC,batch=a.BATCH,gamma=a.GAMMA,
        workers=5,seconds=1500,primary="failures then mean delay on common complete traces by regime",
        response="greedy changes at same intersection, phase and peer phase/age, compare initialization"))
    check(dest)
    with ProcessPoolExecutor(5) as pool:
        jobs = [pool.submit(worker,dest,s,start+1500) for s in (*SEEDS,*BASE)]
        for job in as_completed(jobs):
            print("Finished",job.result()["seed"],round(time.monotonic()-start,1),flush=True)
    save(dest/"complete.json",dict(seconds=time.monotonic()-start,
        hashes={f:digest(dest/f) for f in ["plan.json","gate.json"]+[f"{s}-done.json" for s in (*SEEDS,*BASE)]}))


if __name__=="__main__":
    main()
