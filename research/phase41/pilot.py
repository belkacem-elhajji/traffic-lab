"""Matched reward pilot based on the unchanged Phase 40 learner."""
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
from research.demand import REGIMES
from research.phase40.pilot import checkpoint,epsilon
import shutil

BASE = ("fixed30","scripted","actuated","pressure")
EPISODES = 30


ARMS = ("A","B","C")
OLD = ROOT/"runs/phase40-1o3x881c"


def level(groups,j,q,outstanding):
    stopped = 0
    pressures = []
    for h in (0,2):
        v = 0.
        for lane,exits in groups[j,h].items():
            stopped += q[lane]
            v += q[lane]-sum(q[k] for k in exits)/len(exits)
        pressures.append(v)
    return outstanding+2*stopped+abs(pressures[0]-pressures[1])


def reward(arm,original,dt,start,end,penalty):
    require(dt>0 and arm in ARMS,"Interval")
    if arm=="A":
        return original
    if arm=="B":
        return (original+penalty)*(1-a.GAMMA**33)/(1-a.GAMMA**dt)-penalty
    return (start-end)/100-penalty


class Trial(a.Policy):
    def close_interval(self,j,q):
        e = self.active[j]
        dt = self.t-e["t"]
        penalty = a.GAMMA**dt*120*self.outstanding/10000 if self.t==LIMIT else 0.
        e["original"] = e["return"]
        e["return"] = reward(self.arm,e["original"],dt,e["start_level"],
                             level(self.groups,j,q,self.outstanding),penalty)

    def act(self,j,clock,q,n,request):
        choice = clock.phase%2==0 and clock.age==30
        if choice and j in self.active:
            self.close_interval(j,q)
        req = super().act(j,clock,q,n,request)
        if choice:
            self.active[j]["start_level"] = level(self.groups,j,q,self.outstanding)
        return req

    def finish(self):
        for j in self.active:
            self.close_interval(j,self.qhistory[-1])
        return dict(super().finish(),arm=self.arm)


def worker(dest,seed,deadline):
    configure()
    arm = dest.name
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
        adapter = Trial(name,model,route,epsilon(ep) if train else 0) if model else (
            a.Fixed() if seed=="fixed30" else None)
        if model:
            adapter.arm = arm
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
    return arm,seed


def main():
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase41-"))
    print(dest,flush=True)
    require(digest(OLD/"plan.json")==read(OLD/"complete.json")["hashes"]["plan.json"],"Prior plan")
    plan = read(OLD/"plan.json")
    require(plan["code"]["agent.py"]==digest(Path(a.__file__)) and plan["seeds"]==list(SEEDS)
            and plan["torch"]==str(torch.__version__),"Phase 40")
    plan.update(base="0cf66f6",arms=ARMS,code={"pilot.py":digest(Path(__file__)),"agent.py":digest(Path(a.__file__))},
        rewards=["original","discounted mean scaled to 33s","change in congestion and pressure /100"],
        response="immediate switches, 15s holds, queue swaps on common A states, own behavior",
        primary="failures, then common-complete mean delay by regime against A and four baselines")
    save(dest/"plan.json",plan)
    check(dest)
    for arm in ARMS:
        sub = dest/arm
        sub.mkdir()
        shutil.copyfile(dest/"plan.json",sub/"plan.json")
        for c in plan["cases"]:
            require(c["split"] in ("train","validation") and digest(OLD/c["route"])==c["sha"],"Demand")
            shutil.copyfile(OLD/c["route"],sub/c["route"])
    jobs = [(arm,s) for arm in ARMS for s in SEEDS]+[("A",s) for s in BASE]
    with ProcessPoolExecutor(5) as pool:
        futures = [pool.submit(worker,dest/arm,s,start+1500) for arm,s in jobs]
        for f in as_completed(futures):
            print("Finished",f.result(),round(time.monotonic()-start,1),flush=True)
    save(dest/"complete.json",dict(seconds=time.monotonic()-start,
        hashes={f:digest(dest/f) for f in ["plan.json","gate.json"]+[f"{arm}/{s}-done.json" for arm,s in jobs]}))


if __name__=="__main__":
    main()
