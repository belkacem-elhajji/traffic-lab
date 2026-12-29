"""Replay RNG draws only. No gradient, optimizer or simulator."""
from bisect import bisect_left
from collections import Counter
import csv
from itertools import accumulate
from pathlib import Path
import random
import tempfile
import time
import xml.etree.ElementTree as ET

import torch

from research.baseline import ROOT, digest
from research.evaluate import save
from research.train import weights
from research.phase9.sensitivity import SRC, agents, evidence, margins
from research.reporting.phase5 import export, read, require


def flags(seed, j, index, eps, raw):
    rng = random.Random(f"{seed}/{j}/{index}")
    result = []
    for step in raw:
        explore = rng.random() < eps
        result.append(int(explore))
        if explore:
            require(rng.randrange(2) == step["action"], "Exploration stream drift")
    return result


def events(raw):
    return list(accumulate((s["seconds"] for s in raw), initial=30))


def boundaries(times, i, seconds):
    end = bisect_left(times, times[i]+seconds)
    require(end < len(times) and times[end] == times[i]+seconds, "Decision boundary")
    return i+1, end


def costs(path, route):
    due = Counter(int(float(v.get("depart"))) for v in ET.parse(path/route).findall("vehicle"))
    inserted = Counter(int(float(v.get("depart"))) for v in ET.parse(path/"trips.xml").findall("tripinfo"))
    rewards, pending = [], 0
    with (path/"queues.csv").open(newline="") as fp:
        for i,row in enumerate(csv.DictReader(fp)):
            pending += due[i]-inserted[i]
            require(int(row.pop("end_s")) == i+1 and pending >= 0, "Insertion")
            rewards.append(-(pending+sum(map(int,row.values())))/100)
    require(pending == 0, "Unresolved arrivals")
    return rewards


def replay_counts(state, sizes, batch=128, steps=150):
    rng = random.Random()
    rng.setstate(state)
    counts = Counter()
    for size in sizes:
        for _ in range(steps):
            counts.update(rng.sample(range(size), batch))
    return counts, rng.getstate()


def classify(data, agent):
    gap = margins(agent,[x["state"] for x in data])
    return [int(bool(x["action"]) != bool(v)) for x,v in zip(data,gap>0)]


@torch.inference_mode()
def run():
    torch.set_num_threads(1)
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="exploration9-"))
    print(dest,flush=True)
    plan = read(SRC/"plan.json")
    lookup = evidence(plan)
    rows, draws = [], []
    for seed in plan["seeds"]:
        warm, prefix = agents(0,seed,15,plan)
        for period in plan["periods"]:
            final, end = agents(period,seed,30,plan)
            known = {16:warm, 21:agents(period,seed,20,plan)[0], 26:agents(period,seed,25,plan)[0]}
            offsets, hits = {}, {}
            for j in ("J1","J2"):
                w = prefix[j]["replay"]
                x = end[j]["replay"]
                sizes = [lookup[f"train-{period}-{seed}",c["seed"]][0]["adapter"][j]["replay_size"]
                         for c in plan["cases"][15:30]]
                hits[j], state = replay_counts(prefix[j]["rng"], sizes)
                require(len(x)==sizes[-1] and state==end[j]["rng"] and sum(hits[j].values())==2250*128,
                        "Replay draw drift")
                offsets[j] = len(w)
                starts = [0]+[i+1 for i,v in enumerate(w) if v[4] is None]
                warm_mixed = warm_hits = 0
                for lo,hi in zip(starts,starts[1:]):
                    for i in range(lo,hi):
                        require(w[i][:2] == x[i][:2], "Warm-up order")
                        warm_hits += hits[j][i]
                        if x[i][3]>w[i][3]:
                            warm_mixed += hits[j][i]
                draws.append(dict(period=period,seed=seed,light=j,warmup=len(w),total=len(x),
                                  warm_draws=warm_hits,warm_mixed=warm_mixed,draws=sum(hits[j].values())))
            for c in plan["cases"][15:30]:
                ep, eps = c["index"]+1, plan["epsilon"][c["index"]]
                r,path = lookup[f"train-{period}-{seed}",c["seed"]]
                raw, times, randoms = {}, {}, {}
                for j in ("J1","J2"):
                    raw[j] = read(path/(j+"-intervals.json"))
                    times[j] = events(raw[j])
                    randoms[j] = flags(seed,j,c["index"],eps,raw[j])
                    require(times[j][-1] == r["end_s"] and sum(randoms[j]) == r["adapter"][j]["random_actions"],
                            "Behavior timestamps")
                rew = costs(path,c["route"])
                for j,other in (("J1","J2"),("J2","J1")):
                    info = r["adapter"][j]
                    data = read(path/(j+"-windows.json"))
                    historical = None
                    if ep in known:
                        a = known[ep][j]
                        require(weights(a)==info["before"], "Behavior checkpoint")
                        historical = classify(raw[j],a)
                        require(all(not d or f for d,f in zip(historical,randoms[j])), "Greedy drift")
                    final_diff = classify(raw[j],final[j])
                    mixed = 0
                    for i,window in enumerate(data):
                        step = raw[j][i]
                        lo,hi = boundaries(times[j],i,window["seconds"])
                        t,until = times[j][i],times[j][hi]
                        count = sum(randoms[j][lo:hi])
                        mixed += count>0
                        peer = randoms[other][bisect_left(times[other],t+1):bisect_left(times[other],until)]
                        pos = offsets[j]+i
                        original = end[j]["replay"][pos]
                        require(window["reward"]==original[2] and window["seconds"]==original[3]
                                and window["action"]==original[1], "Replay identity")
                        rows.append(dict(period=period,seed=seed,light=j,episode=ep,regime=c["regime"],
                                         epsilon=eps,t=t,action=step["action"],age=round(step["state"][-1]*30)+30,
                                         initial_random=randoms[j][i],opportunities=hi-lo,random=count,
                                         first_random=randoms[j][lo] if lo<hi else None,
                                         peer_random=sum(peer),observed_diff=sum(historical[lo:hi]) if historical is not None else None,
                                         final_diff=sum(final_diff[lo:hi]),seconds=window["seconds"],
                                         reward=window["reward"],draws=hits[j][pos],
                                         cost120=round(-sum(rew[t:t+120])*100,4)))
                    require(mixed==info["intermediate_random"], "Exposure drift")
                    offsets[j] += len(data)
                    require(offsets[j]==info["replay_size"], "Buffer size")
            print(period,seed,len(rows),flush=True)
    export(dest/"windows.csv",rows)
    export(dest/"draws.csv",draws)
    save(dest/"audit.json",dict(seconds=time.monotonic()-start,source=digest(SRC/"plan.json"),
                                code=digest(Path(__file__)),windows=len(rows)))


if __name__=="__main__":
    run()
