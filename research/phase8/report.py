"""Verify the frozen paired comparison, including the archived one-step control."""
import csv
import math
from pathlib import Path
from statistics import mean
import sys
import tempfile
import zipfile

import torch

from research.baseline import ROOT, digest
from research.phase6.report import collect as prior, diagnostics
from research.phase7.branches import SOURCE
from research.phase7.lookahead import accumulated
from research.reporting.phase5 import export, read, require, interval, METRICS
from research.train import Pair, weights


def verify_windows(path, light, info):
    raw = read(path/(light+"-intervals.json"))
    data = read(path/(light+"-windows.json"))
    require(len(data) == info["windows"] and len(raw)-len(data) == info["omitted"], "Window count")
    for start, x in enumerate(data):
        n, reward, successor = accumulated(raw[start:start+120], 120)
        require(n == x["seconds"] and math.isclose(x["reward"], reward, abs_tol=1e-8)
                and raw[start]["action"] == x["action"] and raw[start]["state"] == x["state"]
                and successor == x["successor"], "Window drift")
    if len(raw) > len(data):
        require(sum(x["seconds"] for x in raw[len(data):]) < 120 and raw[-1]["successor"] is not None,
                "Invalid censoring")


def audit(folder, dest):
    plan = read(folder/"plan.json")
    done = read(folder/"complete.json")
    require(digest(folder/"plan.json") == done["plan_hash"] and
            digest(SOURCE/"plan.json") == plan["source_hash"] and
            digest(Path(__file__).with_name("pilot.py")) == plan["multi_code"], "Plan mismatch")
    require(max(done["worker_seconds"].values()) <= plan["budget_per_seed_s"], "Budget")
    records, controls = prior(SOURCE)
    for r in records:
        r["method"] = "one" if r["seed"] else "baseline"
        if r["arm"] == "0":
            r["method"] = "shared"
    old = {}
    for p in SOURCE.glob("*/manifest.json"):
        r = read(p)
        old[r["policy"],r["seed"]] = r
    current, learning = {}, []
    cases = {c["seed"]:c for c in plan["cases"]}
    for p in sorted(folder.glob("*/manifest.json")):
        r = read(p)
        if r["seed"] == 42:
            continue
        key = (r["policy"], r["seed"])
        require(key not in current and r["status"] in ("ok","failed"), "Missing run")
        current[key] = r
        for field in ("scheduled","inputs","config","code","arguments","sumo","python","seed"):
            require(r[field] == old[key][field], "Not matched "+field)
        c = cases[r["seed"]]
        require(digest(p.parent/c["route"]) == c["sha256"], "Demand")
        require(not r["teleports"] and not r["collision_samples"], "Incident")
        require((r["status"] == "ok") == (r["unfinished"] == 0) == ("mean_delay_s" in r), "Service")
        row = dict(stage=c["split"], method="multi", arm=r["policy"].split("-")[1],
                   seed=r["adapter"]["seed"], demand=c["demand"], regime=c["regime"],
                   status=r["status"], scheduled=r["scheduled"], arrived=r["arrived"],
                   completion_pct=100*r["arrived_at_horizon"]/r["scheduled"],
                   pending=r["scheduled"]-r["departed"], end_s=r["end_s"], wall_s=r["wall_s"])
        row.update({k:r.get(k) for k in METRICS if k != "completion_pct"})
        if c["split"] == "validation":
            row.update(diagnostics(p.parent, r))
        else:
            r["ledger"] = read(p.parent/"learning.json")
        records.append(row)
    require(len(current) == 270, "Incomplete campaign")
    with zipfile.ZipFile(dest/"policies.zip", "x", zipfile.ZIP_DEFLATED) as z:
        z.write(folder/"plan.json", "plan.json")
        z.writestr("README.md", """Phase 8 frozen online policies for SUMO simulation only.
Files identify the target-copy period and seed. J1 and J2 contain the episode-30 online
state dictionaries. Use weights_only=True on trusted local files and strict loading into
research.ddqn.Agent.online. Evaluate greedily with research.ddqn.encode and the simulation
signal controller. Training replay and optimizer states remain in the full checkpoints.
""")
        for period in plan["periods"]:
            for seed in plan["seeds"]:
                pair, ep = Pair.restore(folder/str(period)/f"seed-{seed}-ep-30.pt", done["plan_hash"])
                require(ep == 30 and pair.seed == seed, "Checkpoint")
                file = dest/f"multistep-{period}-seed-{seed}.pt"
                torch.save({j:a.online.state_dict() for j,a in pair.agents.items()}, file)
                loaded = torch.load(file, map_location="cpu", weights_only=True)
                for j, a in pair.agents.items():
                    a.online.load_state_dict(loaded[j], strict=True)
                    before, events = pair.initial[j], []
                    for i in range(15,30):
                        key = f"train-{period}-{seed}", 11000+i
                        r = current[key]
                        info = r["adapter"][j]
                        path = folder/r["folder"]
                        verify_windows(path, j, info)
                        if i == 15:
                            for name in ("signals.csv","queues.csv"):
                                require(digest(path/name) == digest(SOURCE/old[key]["folder"]/name), "Warm-up")
                        update = r["ledger"]["agents"][j]
                        ref = read(SOURCE/old[key]["folder"]/"learning.json")["agents"][j]
                        require(info["before"] == info["after"] == before and
                                info["epsilon_end"] == old[key]["adapter"][j]["epsilon_end"] and
                                update["copies"] == ref["copies"] and
                                update["updates"] == ref["updates"] == (i-14)*150, "Schedule")
                        events.extend(update["copies"])
                        before = update["after"]
                        learning.append(dict(seed=seed, period=period, light=j, episode=i+1,
                                             epsilon=info["epsilon_end"], updates=update["updates"],
                                             copies=" ".join(map(str,update["copies"])), loss=update["mean_loss"],
                                             **{k:info[k] for k in ("calls","random_actions","windows","elapsed",
                                                                   "intermediate_random","omitted","censored",
                                                                   "short_terminal","replay_size")}))
                    require(events == list(range(period,2251,period)) and a.updates == 2250
                            and weights(a) == before, "Target or checkpoint")
                    for i in range(12):
                        r = current[f"validation-{period}-{seed}",12000+i]
                        x = r["adapter"][j]
                        require(x["before"] == x["after"] == before and x["updates"] == 2250 and
                                x["random_actions"] == x["epsilon_end"] == 0, "Validation drift")
                z.write(file, file.name)
    return records, learning, controls


def summarize(records):
    summary, effects = [], []
    for regime in ("light","directional","surge"):
        group = [r for r in records if r["stage"]=="validation" and r["regime"]==regime]
        lookup = {(r["method"],r["arm"],r["seed"],r["demand"]):r for r in group}
        seeds = sorted({r["seed"] for r in group if r["seed"]})
        traces = sorted({r["demand"] for r in group})
        require(len(lookup)==92 and len(seeds)==5 and len(traces)==4, "Missing pair")
        for method, arm in sorted({(x["method"],x["arm"]) for x in group}):
            sample = [x for x in group if (x["method"],x["arm"]) == (method,arm)]
            out = dict(regime=regime,method=method,arm=arm,n=len(sample),
                       failures=sum(x["status"]!="ok" for x in sample))
            for metric in (*METRICS,"forced_pct","mean_green_s"):
                values = [x[metric] for x in sample]
                out[metric] = None if None in values else round(mean(values),3)
            n = sum(x["red_heavier"] or 0 for x in sample)
            out["red_heavier"] = n
            out["held_pct"] = round(100*sum(x["held"] for x in sample)/n,3) if n else None
            summary.append(out)
        for period in ("250","1000"):
            for metric in ("completion_pct","forced_pct","mean_delay_s","worst_origin_mean_s","p95_delay_s"):
                block = [x for x in group if x["arm"]==period]
                if any(x[metric] is None for x in block):
                    continue
                matrix = [[lookup["multi",period,s,t][metric]-lookup["one",period,s,t][metric]
                           for t in traces] for s in seeds]
                delta, lo, hi = interval(matrix)
                effects.append(dict(regime=regime,period=period,metric=metric,delta=delta,
                                    lower=lo,upper=hi,negative_pairs=sum(x<0 for row in matrix for x in row)))
    return summary, effects


if __name__ == "__main__":
    torch.set_num_threads(1)
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs", prefix="analysis8-"))
    print(dest, flush=True)
    records, learning, controls = audit(Path(sys.argv[1]), dest)
    summary, effects = summarize(records)
    export(dest/"episodes.csv", sorted(records, key=lambda x:(x["stage"]!="validation",x["demand"],x["arm"])))
    export(dest/"learning.csv", learning)
    export(dest/"one_step_learning.csv", controls)
    export(dest/"summary.csv", summary)
    export(dest/"effects.csv", effects)
    print((dest/"summary.csv").read_text())
