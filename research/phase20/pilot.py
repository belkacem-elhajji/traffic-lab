"""Frozen own-policy continuation after one action at a Phase 18 anchor."""
from concurrent.futures import ProcessPoolExecutor, as_completed
from pathlib import Path
import tempfile
import time
import torch

from research.baseline import digest
from research.evaluate import evaluate,save
from research.gate import check
from research.phase6.pilot import configure,Trial
from research.phase7.branches import SOURCE,prefix
from research.phase13.replay import RUN,SEEDS
from research.phase16.branches import PressureProbe
from research.phase18.pilot import snapshot
from research.phase19.audit import SRC,models
from research.reporting.phase5 import read,require
from research.signals import Request,LIGHTS
from research.train import LIMIT,Pair,timeout_only,weights
from research.verify_replay import verify_intervals

ARMS = ("15A","15C","15D","17balanced","17uniform")
POLICIES = [(arm,s) for arm in ARMS for s in SEEDS]


def setup():
    global bank
    configure()
    bank = models()


class Own(PressureProbe):
    def start(self,c,out,groups):
        self.conn = c
        self.future = {j:[] for j in LIGHTS}
        super().start(c,out,groups)

    def choose(self,j,state,request):
        self.calls[j] += 1
        x = self.anchor
        if self.t <= x["t"]:
            if self.t==x["t"] and j==x["light"]:
                require(list(state)==x["state"] and len(self.samples[j])==x["idx"],"Decision")
                self.found["snapshot"] = snapshot(self.conn,self.out/"anchor.xml")
                require(self.found["snapshot"]==x["snapshot"],"SUMO state")
                return self.forced
            return int(request==Request.SWITCH)
        action = self.agents[j].choose(state)
        self.future[j].append((self.t,state,action))
        return action

    def finish(self):
        require("snapshot" in self.found,"Missing intervention")
        save(self.out/"choices.json",self.future)
        return dict(Trial.finish(self),snapshot=self.found["snapshot"],arm=self.arm,
                    trace=self.anchor["trace"],time=self.anchor["t"],light=self.anchor["light"],
                    forced=self.forced)


@torch.inference_mode()
def agrees(agent,states,actions):
    if not len(states):
        return True
    y = agent.online(states)
    gap = y[:,1]-y[:,0]
    require(bool(torch.isfinite(gap).all()),"Nonfinite output")
    # Repeat close margins using the exact single-state inference path.
    for i in (gap.abs()<.01).nonzero().flatten().tolist():
        q = agent.online(states[i])
        gap[i] = q[1]-q[0]
    return torch.equal((gap>0).long(),actions)


def compatible(choices,remaining,models_by_key):
    candidates = list(remaining)
    for j in LIGHTS:
        states = torch.tensor([x[1] for x in choices[j]],dtype=torch.float32)
        actions = torch.tensor([x[2] for x in choices[j]],dtype=torch.long)
        candidates = [(arm,s) for arm,s in candidates if agrees(models_by_key[arm,s,j],states,actions)]
    return candidates


def simulate(folder,c,x,act,arm,s):
    route = SOURCE/c["route"]
    require(c["split"]=="train" and 1000<=x["trace"]<1030 and digest(route)==c["sha"],"Demand")
    pair = Pair(s)
    pair.agents = {j:bank[arm,s,j] for j in LIGHTS}
    pair.initial = {j:weights(a) for j,a in pair.agents.items()}
    trial = Own(route,pair,"validation",0,250)
    trial.anchor,trial.forced,trial.arm = x,act,arm
    trial.policy_name = f"own20-{arm}-{s}-{act}"
    r = evaluate(folder,route,c["seed"],trial.policy_name,LIMIT,trial)
    require(r["status"]=="ok" or timeout_only(r),"Unexpected failure")
    path = folder/r["folder"]
    base = SRC/x["switch" if act else "hold"]
    ref = read(base/"manifest.json")
    for field in ("scheduled","inputs","config","code","arguments","sumo","python","seed"):
        require(r[field]==ref[field],"Mismatch "+field)
    for name,n in (("signals.csv",2*(x["t"]+1)),("queues.csv",x["t"]+1)):
        require(prefix(base/name,n)==prefix(path/name,n),"Prehistory or simultaneous decision")
    if not r["unfinished"]:
        verify_intervals(path,r)
    for j in LIGHTS:
        a = r["adapter"][j]
        require(a["before"]==a["after"]==pair.initial[j] and
                a["epsilon_end"]==a["random_actions"]==0,"Frozen")
    return path,trial.future


def task(folder,c,x,act):
    remaining = list(POLICIES)
    histories = []
    while remaining:
        arm,s = remaining[0]
        path,future = simulate(folder,c,x,act,arm,s)
        matched = compatible(future,remaining,bank)
        require((arm,s) in matched,"Representative mismatch")
        histories.append(dict(folder=path.name,matched=matched,choices=digest(path/"choices.json"),
                              manifest=digest(path/"manifest.json")))
        remaining = [z for z in remaining if z not in matched]
    row = dict(anchor=x,action=act,histories=histories)
    save(folder/f'{x["trace"]}-{x["light"]}-{x["phase"]}-{act}.json',row)
    return row


def main():
    start = time.monotonic()
    configure()
    folder = Path(tempfile.mkdtemp(dir=RUN,prefix="phase20-"))
    print(folder,flush=True)
    done = read(SRC/"complete.json")
    require(all(digest(SRC/(k+".json"))==done[k] for k in ("results","design")),"Phase 18")
    cases = {c["trace"]:c for c in read(SRC/"design.json")["cases"]}
    anchors = [x for block in read(SRC/"results.json") for x in block["pairs"]]
    require(len(anchors)==80,"Anchors")
    save(folder/"design.json",dict(source=done,base="dcbbb72",code=digest(Path(__file__)),
         policies=POLICIES,workers=5,anchor="Phase 18 simultaneous actions, then both signals greedy",
         primary="120 s minimum legal tail gap MAE vs realized, matched to Phase 19",
         failure="retain incomplete and omit both from final reward and delay statistics"))
    check(folder)
    results = []
    with ProcessPoolExecutor(5,initializer=setup) as pool:
        jobs = [pool.submit(task,folder,cases[x["trace"]],x,a) for x in anchors for a in (0,1)]
        for job in as_completed(jobs):
            results.append(job.result())
            if len(results)%10==0:
                print("Verified",len(results),sum(len(x["histories"]) for x in results),
                      round(time.monotonic()-start,1),flush=True)
    save(folder/"results.json",results)
    save(folder/"complete.json",dict(seconds=time.monotonic()-start,design=digest(folder/"design.json"),
                                    results=digest(folder/"results.json")))


if __name__=="__main__":
    main()
