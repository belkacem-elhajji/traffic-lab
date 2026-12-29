"""Check the exact Phase 15 experience and draw plan before proposing fitting."""
from pathlib import Path
import tempfile
import time
import numpy as np
import torch

from research.baseline import digest
from research.evaluate import save
from research.phase6.pilot import configure,exploration
from research.phase7.branches import SOURCE
from research.phase9.exploration import flags
from research.phase9.sensitivity import margins
from research.phase13.replay import inputs,checkpoint,model,RUN,SEEDS
from research.phase14.pilot import data_for
from research.phase18.censor import ledger
from research.phase19.audit import models,TRAIN
from research.phase22.core import boundaries,endpoints,discounts,returns,inside
from research.reporting.phase5 import require,read,export

CONFIG = {"original":("queue",.995,120),"long":("outstanding",.9995,1800),
          "undiscounted":("outstanding",1.,1800)}
LIGHTS = ("J1","J2")


def draws(seed,j,info):
    path = TRAIN["15"]/f"draws-{seed}-{j}.pt"
    require(digest(path)==info["full_draws"],"Draw hash")
    ids = torch.load(path,weights_only=True,map_location="cpu").numpy()
    require(ids.shape==(750,128) and ids.max()<info["n"],"Draws")
    return np.bincount(ids.ravel(),minlength=info["n"])


def episode(path,c,seed,ep,agents,expected,offset):
    r = read(path/"manifest.json")
    require(r["status"]=="ok" and not r["unfinished"] and c["split"]=="train" and
            r["seed"]==c["seed"]==10999+ep and digest(path/c["route"])==c["sha256"],"History")
    series = ledger(path,c["route"],r)
    raw,times,masks = {},{},{}
    for j in LIGHTS:
        seq = read(path/(j+"-intervals.json"))
        raw[j] = seq
        times[j] = boundaries(seq,r["end_s"])
        t = times[j]
        vals = returns(series["queue"],t[:-1],t[1:],.995)
        acts = np.array([x["action"] for x in seq])
        eps = exploration(ep-1)
        random = np.array(flags(seed,j,ep-1,eps,seq),dtype=bool)
        require(int(random.sum())==r["adapter"][j]["random_actions"],"Exploration")
        masks[j] = dict(total=np.ones(len(seq),dtype=int),explored=random)
        for k,agent in agents[j].items():
            greedy = (margins(agent,[x["state"] for x in seq])>0).numpy()
            masks[j][k] = greedy!=acts
        require(not np.any(masks[j]["initial"] & ~random),"Greedy mismatch")
        for i,x in enumerate(seq):
            old = expected[j][offset[j]+i]
            require(list(old.state)==x["state"] and old.action==x["action"] and
                    old.seconds==x["seconds"] and abs(old.reward-vals[i])<1e-7 and
                    abs(x["reward"]-vals[i])<1e-7 and
                    (old.successor is None)==(x["successor"] is None),"Replay drift")
    return raw,times,masks,series


def measure(seq,j,times,masks,series):
    t = times[j]
    start = t[:-1]
    result = {}
    for name,(cost,gamma,n) in CONFIG.items():
        stop,elapsed,terminal = endpoints(t,n)
        end = t[stop]
        result[name+"_prefix"] = returns(series[cost],start,end,gamma)
        result[name+"_weight"] = discounts(elapsed,terminal,gamma)
        if name=="undiscounted":
            continue
        result[name+"_seconds"] = elapsed
        result[name+"_terminal"] = terminal.astype(int)
        result[name+"_short"] = (elapsed<n).astype(int)
        result[name+"_start_count"] = stop-np.arange(len(seq))
        for k in masks[j]:
            for light in LIGHTS:
                count = inside(times[light][:-1],start,end,masks[light][k])
                result[name+"_"+("own" if j==light else "other")+"_"+k] = count
        require(np.array_equal(result[name+"_own_total"],result[name+"_start_count"]-1),"Indices")
    return result


@torch.inference_mode()
def main():
    start = time.monotonic()
    configure()
    dest = Path(tempfile.mkdtemp(dir=RUN,prefix="phase22-"))
    print(dest,flush=True)
    checks,records = inputs()
    bank = models()
    cases = read(SOURCE/"plan.json")["cases"][:16]
    info = {(r["seed"],r["light"]):r for r in read(TRAIN["15"]/"plan.json")["inputs"]}
    rows,history = [],[]
    for seed in SEEDS:
        init = checkpoint(8,250,seed,15,checks)
        expected,freq,agents = {},{},{}
        offset = dict.fromkeys(LIGHTS,0)
        for j in LIGHTS:
            expected[j],sha,before,_ = data_for(records,seed,j,init[j])
            spec = info[seed,j]
            require((sha,before,len(expected[j]))==(spec["raw"],spec["initial"],spec["n"]),"Reference")
            freq[j] = draws(seed,j,spec)
            agents[j] = dict(initial=model(init[j]),uniform=bank["15A",seed,j],
                             balanced=bank["17balanced",seed,j])
        paths = {read(p)["seed"]-10999:p.parent for p in SOURCE.glob(f"train-0-{seed}-*/manifest.json")}
        require(set(paths)==set(range(1,16)),"Warmup")
        paths[16] = records[8,250,seed,16][1]
        for ep,c in enumerate(cases,1):
            path = paths[ep]
            raw,times,masks,series = episode(path,c,seed,ep,agents,expected,offset)
            label = dict(seed=seed,episode=ep,trace=c["demand"],regime=c["regime"])
            history.append(dict(**label,folder=path.name,manifest=digest(path/"manifest.json"),
                                end=len(series["queue"]),epsilon=exploration(ep-1)))
            for j in LIGHTS:
                result = measure(raw[j],j,times,masks,series)
                for i,x in enumerate(raw[j]):
                    ix = offset[j]+i
                    rows.append(dict(**label,light=j,index=ix,draws=int(freq[j][ix]),start=times[j][i],
                        action=x["action"],**{k:v[i] for k,v in result.items()}))
                offset[j] += len(raw[j])
        require(all(offset[j]==len(expected[j]) for j in LIGHTS),"Missing starts")
    require(len(rows)==25226 and sum(r["draws"] for r in rows)==960000,"Panel")
    export(dest/"starts.csv",rows)
    export(dest/"histories.csv",history)
    save(dest/"audit.json",dict(seconds=time.monotonic()-start,config=CONFIG,
        base="a27f6cc",code=digest(Path(__file__)),core=digest(Path(__file__).with_name("core.py")),
        starts=digest(dest/"starts.csv"),prior=digest(TRAIN["15"]/"plan.json")))


if __name__=="__main__":
    main()
