"""Default is a frozen readiness check. The explicit campaign is for Phase 49."""
import argparse
from concurrent.futures import ProcessPoolExecutor,as_completed
from pathlib import Path
import tempfile
import time
import torch

from research.phase49 import agent as a
from research.phase40.pilot import (ROOT,SEEDS,BASE,REGIMES,configure,check,epsilon,generate,digest,
    require,read,save,weights,evaluate,timeout_only,LIMIT)
from research.phase40.audit import verify,load,checkpoint as reference
from research.phase42.pilot import OLD
from research.phase41 import pilot as reward_source
BASE = (*BASE,'graded')


def restore(path,sha,plan,seed,ep):
    require(digest(path)==sha,"Checkpoint integrity")
    m = torch.load(path,weights_only=True,map_location="cpu")
    require(m["fields"]==a.FIELDS and m["actions"]==a.ACTIONS and m["plan"]==digest(plan)
            and (m["seed"],m["episode"])==(seed,ep) and m["updates"]==ep*a.old.UPDATES,"Schema")
    agent = a.Agent(seed)
    agent.online.load_state_dict(m["online"],strict=True)
    agent.target.load_state_dict(m["target"],strict=True)
    agent.opt.load_state_dict(m["optimizer"])
    agent.rng.setstate(m["rng"])
    agent.memory,agent.updates = m["memory"],m["updates"]
    return agent


def checkpoint(dest,agent,seed,ep):
    plan = dest/"plan.json"
    path = dest/f"seed{seed}-{ep}.pt"
    with path.open("xb") as f:
        torch.save(dict(seed=seed,episode=ep,fields=a.FIELDS,actions=a.ACTIONS,plan=digest(plan),
            online=agent.online.state_dict(),target=agent.target.state_dict(),updates=agent.updates,
            optimizer=agent.opt.state_dict(),rng=agent.rng.getstate(),memory=agent.memory),f)
    sha = digest(path)
    restored = restore(path,sha,plan,seed,ep)
    require(weights(agent)==weights(restored),"Round trip")
    return sha


def worker(dest,kind,seed,deadline):
    configure()
    plan = read(dest/"plan.json")
    smoke = plan["mode"]=="check"
    name = kind+str(seed) if seed else kind
    model = None
    snapshots,rows = {},[]
    if kind=="hybrid":
        model = a.Agent(seed)
        snapshots[0] = checkpoint(dest,model,seed,0)
    elif kind=="graded":
        model = a.graded()
    elif kind=="B":
        file = OLD/"B"/f"{seed}-done.json"
        require(digest(file)==read(OLD/"complete.json")["hashes"]["B/"+file.name],"B provenance")
        model = reference(OLD/"B",seed,30,read(file)["snapshots"])
    for c in plan["cases"]:
        train = c["split"]=="train"
        if train and kind!="hybrid":
            continue
        require(time.monotonic()<deadline,"Time guard")
        ep = c["episode"]
        route = dest/c["route"]
        require(digest(route)==c["sha"] and (not train or not smoke),"Demand")
        adapter = a.old.Fixed() if kind=="fixed30" else None
        if model:
            adapter = (a.Policy if kind!="B" else a.old.Policy)(name,model,route,epsilon(ep) if train else 0)
        m = evaluate(dest,route,c["trace"]+10000,name,LIMIT,adapter)
        require(m["status"]=="ok" or timeout_only(m),str(m.get("error")))
        path = dest/m["folder"]
        files = ["manifest.json","queues.csv","signals.csv","trips.xml"]
        row = dict(**c,policy=name,folder=path.name,unfinished=m["unfinished"],seconds=m["wall_s"])
        if model:
            files.append("decisions.json")
            events = read(path/"decisions.json")
            verify(load(path/"signals.csv"),events,m["end_s"])
            v = m["adapter"]
            require(v["weights"]==weights(model) and (train or v["epsilon"]==v["random"]==0),"Frozen")
            row.update(decisions=len(events),explored=v["random"],epsilon=v["epsilon"],before=weights(model))
            if train:
                row["loss"] = model.fit(adapter.batch)
                if ep%10==0:
                    snapshots[ep] = checkpoint(dest,model,seed,ep)
            row.update(after=weights(model),updates=model.updates,copies=model.updates//a.old.SYNC)
        row["hashes"] = {f:digest(path/f) for f in files}
        rows.append(row)
        save(dest/f"{name}-{c['trace']}.json",row)
    save(dest/f"{name}-done.json",dict(snapshots=snapshots,rows=rows))
    return name


def main(campaign=False):
    configure()
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase49-" if campaign else "check49-"))
    print(dest,flush=True)
    cases = []
    splits = [("train",1100,30),("validation",2600,12)] if campaign else [("pilot",160,3)]
    for split,first,count in splits:
        for i in range(count):
            regime = REGIMES[i%3]
            route,sha = generate(dest,regime,first+i,split)
            cases.append(dict(split=split,episode=i+1,trace=first+i,regime=regime,route=route.name,sha=sha))
    if campaign:
        require(digest(OLD/"complete.json")==read(ROOT/"results/phase41/audit.json")["source"] and
                digest(OLD/"plan.json")==read(OLD/"complete.json")["hashes"]["plan.json"] and
                cases==read(OLD/"plan.json")["cases"],"Phase 41 match")
    jobs = ([("hybrid",s) for s in SEEDS]+[("B",s) for s in SEEDS]+[(k,0) for k in BASE]
            if campaign else [("hybrid",SEEDS[0])])
    save(dest/"plan.json",dict(mode="campaign" if campaign else "check",jobs=jobs,cases=cases,
        fields=a.FIELDS,actions=a.ACTIONS,torch=str(torch.__version__),gamma=a.GAMMA,
        updates=a.old.UPDATES,batch=a.old.BATCH,sync=a.old.SYNC,workers=5 if campaign else 1,
        code={f.relative_to(ROOT).as_posix():digest(f) for f in
              map(Path,(__file__,a.__file__,a.old.__file__,reward_source.__file__))},
        base="09c3838",step=a.STEP,reward="Phase 41 B",
        fairness="No increases in secondary mean, p95 or unfinished vs B",
        primary="failures first, common-complete delay by regime, check mean and p95 on each origin"))
    check(dest)
    deadline = start+1500
    if campaign:
        with ProcessPoolExecutor(5) as pool:
            futures = [pool.submit(worker,dest,k,s,deadline) for k,s in jobs]
            names = [f.result() for f in as_completed(futures)]
    else:
        names = [worker(dest,*jobs[0],deadline)]
    save(dest/"complete.json",dict(seconds=time.monotonic()-start,
        hashes={f:digest(dest/f) for f in ["plan.json","gate.json"]+[n+"-done.json" for n in names]}))


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--campaign",action="store_true",help="Run the full five-seed training comparison")
    main(parser.parse_args().campaign)
