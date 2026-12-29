"""Reconstruct per-second outcomes for matched one-action probes."""
import csv
from collections import Counter
import math
from pathlib import Path
from statistics import mean
import sys
import tempfile
import xml.etree.ElementTree as ET

import torch

from research.baseline import ROOT, digest
from research.ddqn import GAMMA, targets
from research.phase7.branches import SOURCE, paired
from research.phase7.toy import toy, discounted
from research.reporting.phase5 import export, read, require, interval
from research.train import Pair, weights


def outcomes(folder, r, change, agent):
    t, j, idx = change["t"], change["j"], change["idx"]
    step = read(folder/(j+"-intervals.json"))[idx]
    route = next(folder.glob("*.rou.xml"))
    due = Counter(int(float(v.get("depart"))) for v in ET.parse(route).findall("vehicle"))
    departed = Counter(int(float(v.get("depart"))) for v in ET.parse(folder/"trips.xml").findall("tripinfo")
                       if float(v.get("depart")) >= 0)
    local, remote, waiting = [], [], []
    lanes = {"-E2_0", "-E3_0", "-E1_0", "E0_0"} if j == "J1" else {"-E4_0", "-E5_0", "-E6_0", "E1_0"}
    pending = 0
    with (folder/"queues.csv").open(newline="") as fp:
        for i, row in enumerate(csv.DictReader(fp)):
            pending += due[i]-departed[i]
            require(pending >= 0 and int(row.pop("end_s")) == i+1, "Timeline")
            if i >= t:
                a = sum(int(row[k]) for k in lanes)
                local.append(-a/100)
                remote.append(-(sum(map(int, row.values()))-a)/100)
                waiting.append(-pending/100)
    require(pending == r["scheduled"]-r["departed"] and len(local) == r["end_s"]-t, "Missing vehicles")
    rewards = [sum(v) for v in zip(local, remote, waiting)]
    n = step["seconds"]
    require(math.isclose(discounted(rewards[:n]), step["reward"], abs_tol=1e-8), "Reward drift")
    x = torch.tensor([step["successor"]], dtype=torch.float32)
    y = targets(torch.tensor([step["reward"]]), torch.tensor([n]), torch.tensor([False]),
                agent.online(x), agent.target(x)).item()
    values = agent.online(torch.tensor(step["state"], dtype=torch.float32))
    require(values.argmax().item() == 0, "Original was not a greedy hold")
    return dict(q=values[step["action"]].item(), immediate=step["reward"], target=y,
                tail_est=y-step["reward"], tail600=GAMMA**n*discounted(rewards[n:600]),
                r33=discounted(rewards[:33]), r120=discounted(rewards[:120]),
                r600=discounted(rewards[:600]), local120=discounted(local[:120]),
                remote120=discounted(remote[:120]), pending120=discounted(waiting[:120]),
                undiscounted120=sum(rewards[:120]), near_return=discounted(rewards))


def training_support(pair, period, seed):
    for j, agent in pair.agents.items():
        for label, fn in (("ordinary hold", lambda s: s.action == 0 and s.state[-1] < 29/30),
                          ("last hold", lambda s: s.action == 0 and s.state[-1] >= 29/30),
                          ("switch", lambda s: s.action == 1)):
            steps = [s for s in agent.replay if fn(s) and s.successor is not None]
            x = torch.tensor([s.state for s in steps], dtype=torch.float32)
            gap = agent.online(x)
            yield dict(period=period, seed=seed, light=j, action=label, n=len(steps),
                       seconds=mean(s.seconds for s in steps), reward=mean(s.reward for s in steps),
                       mean_switch_minus_hold=float((gap[:,1]-gap[:,0]).mean()))


@torch.inference_mode()
def analyze(folder):
    torch.set_num_threads(1)
    plan = read(SOURCE/"plan.json")
    checksum = digest(SOURCE/"plan.json")
    require(read(folder/"complete.json")["pairs"] == 120, "Incomplete replay")
    rows, skipped, support = [], [], []
    for period in plan["periods"]:
        for seed in plan["seeds"]:
            pair, ep = Pair.restore(SOURCE/str(period)/f"seed-{seed}-ep-30.pt", checksum)
            require(ep == 30 and pair.seed == seed, "Wrong model")
            support.extend(training_support(pair, period, seed))
            paths = sorted(folder.glob(f"branch-{period}-{seed}-*/pair.json"))
            require(len(paths) == 12, "Missing trace")
            for path in paths:
                key = read(path)
                old_dir, new_dir = SOURCE/key["original"], path.parent
                h, s = [read(p/"manifest.json") for p in (old_dir, new_dir)]
                paired(h, s, folder)
                change = s["adapter"]["intervention"]
                if not change:
                    skipped.append(key)
                    continue
                j = change["j"]
                agent = pair.agents[j]
                require(weights(agent) == h["adapter"][j]["before"] == s["adapter"][j]["after"], "Weight drift")
                left, right = [outcomes(d, r, change, agent) for d,r in ((old_dir,h),(new_dir,s))]
                row = dict(**key, branch=new_dir.name, **change, hold_unfinished=h["unfinished"],
                           switch_unfinished=s["unfinished"], hold_arrived1500=h["arrived_at_horizon"],
                           switch_arrived1500=s["arrived_at_horizon"],
                           delay_delta=round(s["mean_delay_s"]-h["mean_delay_s"],4)
                           if s["status"] == h["status"] == "ok" else None)
                row.update({"delta_"+k:right[k]-left[k] for k in left})
                for k in ("tail_est","tail600","immediate","target","q"):
                    row["hold_"+k], row["switch_"+k] = left[k], right[k]
                require(abs(row["delta_immediate"]+row["delta_tail600"]-row["delta_r600"]) < 1e-6,
                        "Elapsed time decomposition")
                rows.append(row)
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs", prefix="analysis7-"))
    export(dest/"toy.csv", toy())
    export(dest/"pairs.csv", rows)
    export(dest/"support.csv", support)
    if skipped:
        export(dest/"no_match.csv", skipped)
    print(dest, "no match", len(skipped))
    summaries = []
    for regime in ("light","directional","surge"):
        group = [r for r in rows if r["regime"] == regime]
        for metric in ("delta_q","delta_immediate","delta_tail_est","delta_tail600","delta_target",
                       "delta_r33","delta_r120","delta_r600","delta_local120","delta_remote120",
                       "delta_pending120","delta_undiscounted120","delay_delta"):
            values = [r[metric] for r in group]
            if None in values or not values:
                continue
            avg, low, high = mean(values), None, None
            if len(group) == 40:
                matrix = [[mean(r[metric] for r in group if r["seed"]==seed and r["demand"]==d)
                           for d in sorted({x["demand"] for x in group})] for seed in plan["seeds"]]
                avg, low, high = interval(matrix)
            summaries.append(dict(regime=regime, metric=metric, n=len(values), positive=sum(v>0 for v in values),
                                  mean=avg, lower=low, upper=high))
    export(dest/"summary.csv", summaries)


if __name__ == "__main__":
    analyze(Path(sys.argv[1]))
