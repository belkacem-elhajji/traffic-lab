"""Offline multi-step targets along frozen continuations. Never fits parameters."""
import csv
from pathlib import Path
import sys
import torch

from research.baseline import digest
from research.ddqn import GAMMA
from research.phase7.branches import SOURCE
from research.reporting.phase5 import export, read, require
from research.train import Pair


def accumulated(steps, minimum):
    n, reward = 0, 0.
    for step in steps:
        reward += GAMMA**n * step["reward"]
        n += step["seconds"]
        if n >= minimum or step["successor"] is None:
            return n, reward, step["successor"]
    raise ValueError("Unresolved interval")


def value(agent, s):
    if s is None:
        return 0.
    x = torch.tensor(s, dtype=torch.float32)
    return agent.target(x)[agent.online(x).argmax()].item()


@torch.inference_mode()
def analyze(folder, dest):
    torch.set_num_threads(1)
    rows = []
    with (dest/"pairs.csv").open(newline="") as fp:
        pairs = list(csv.DictReader(fp))
    for k in (250, 1000):
        for seed in read(SOURCE/"plan.json")["seeds"]:
            pair, _ = Pair.restore(SOURCE/str(k)/f"seed-{seed}-ep-30.pt", digest(SOURCE/"plan.json"))
            for r in pairs:
                if int(r["period"]) != k or int(r["seed"]) != seed:
                    continue
                agent = pair.agents[r["j"]]
                paths = SOURCE/r["original"], folder/r["branch"]
                arms = [read(p/(r["j"]+"-intervals.json"))[int(r["idx"]):] for p in paths]
                for limit in (1, 33, 60, 120, 240, 600):
                    h, s = [accumulated(steps, limit) for steps in arms]
                    vals = [reward + GAMMA**n * value(agent, x) for n,reward,x in (h,s)]
                    gap = vals[1] - vals[0]
                    if limit == 1:
                        require(abs(gap-float(r["delta_target"])) < .0002, "One-step drift")
                    rows.append(dict(seed=seed, period=k, regime=r["regime"], demand=r["demand"],
                                     horizon=limit, hold_s=h[0], switch_s=s[0], gap=gap,
                                     realized600=r["delta_r600"]))
    export(dest/"lookahead.csv", rows)
    for name in ("light", "directional", "surge"):
        for limit in (1,33,60,120,240,600):
            group = [r for r in rows if r["regime"] == name and r["horizon"] == limit]
            print(name,limit,"positive",sum(r["gap"]>0 for r in group),
                  "agree600",sum((r["gap"]>0)==(float(r["realized600"])>0) for r in group),
                  "mean",round(sum(r["gap"] for r in group)/len(group),3))


if __name__ == "__main__":
    analyze(Path(sys.argv[1]), Path(sys.argv[2]))
