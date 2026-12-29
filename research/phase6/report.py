"""Independent paired-pilot checks and exports, with no ranking on incomplete blocks."""
import csv
from pathlib import Path
from statistics import mean
import sys
import tempfile

from research.baseline import ROOT, digest
from research.reporting.phase5 import export, read, require, interval, METRICS


def diagnostics(path, r):
    with (path/"signals.csv").open(newline="") as fp:
        rows = list(csv.DictReader(fp))
    require(len(rows) == r["end_s"]*2, "Signal trace")
    durations = [int(x["age_before"]) for x in rows if x["previous"] in ("0", "2")
                 and x["previous"] != x["actual"]]
    require(min(durations) >= 30 and max(durations) <= 60, "Timing")
    result = dict(mean_green_s=mean(durations), ended=len(durations), at_cap=durations.count(60),
                  forced_pct=100*durations.count(60)/len(durations), red_heavier=None, held=None)
    if "adapter" in r:
        heavy = []
        for j in ("J1", "J2"):
            samples = read(path/(j+"-intervals.json"))
            for x in samples:
                s = x["state"]
                diff = round(40*(s[6]+s[9]-s[0]-s[3]))
                if (diff if s[12] else -diff) >= 5:
                    heavy.append(x["action"] == 0)
        result.update(red_heavier=len(heavy), held=sum(heavy))
    return result


def collect(folder):
    plan = read(folder/"plan.json")
    done = read(folder/"complete.json")
    require(done["plan_hash"] == digest(folder/"plan.json"), "Plan changed")
    require(plan["driver"] == digest(Path(__file__).with_name("pilot.py")), "Driver changed")
    require(sum(done["worker_seconds"].values()) <= 1800, "Training budget")
    cases = {c["seed"]: c for c in plan["cases"]}
    require(len(cases) == 42 and all(c["demand"] < 3000 for c in cases.values()), "Demand")
    by_key, records, log = {}, [], []
    signatures = {}
    for path in sorted(folder.glob("*/manifest.json")):
        r = read(path)
        if r["seed"] == 42:
            continue
        c = cases[r["seed"]]
        policy = r["policy"]
        key = policy, c["demand"]
        require(key not in by_key and r["status"] in ("ok", "failed"), str(key))
        require(r["inputs"] == {**plan["inputs"], c["route"]:c["sha256"]} and
                digest(path.parent/c["route"]) == c["sha256"], "Demand mismatch")
        sig = [r[k] for k in ("scheduled", "inputs", "config", "code", "arguments", "sumo", "python")]
        require(signatures.setdefault(c["seed"], sig) == sig and r["code"] == plan["code"], "Unpaired")
        require(r["config"]["limit_s"] == 6000 and not r["teleports"] and not r["collision_samples"], "Incident")
        require((r["status"] == "ok") == (r["unfinished"] == 0) == ("mean_delay_s" in r), "Service")
        arm = policy if policy in plan["baselines"] else policy.split("-")[1]
        seed = r.get("adapter", {}).get("seed", "")
        row = dict(stage=c["split"], arm=arm, seed=seed, demand=c["demand"], regime=c["regime"],
                   status=r["status"], scheduled=r["scheduled"], arrived=r["arrived"],
                   completion_pct=100*r["arrived_at_horizon"]/r["scheduled"],
                   pending=r["scheduled"]-r["departed"], end_s=r["end_s"], wall_s=r["wall_s"])
        row.update({k:r.get(k) for k in METRICS if k != "completion_pct"})
        if c["split"] == "validation":
            row.update(diagnostics(path.parent, r))
        records.append(row)
        by_key[key] = r
        if c["split"] == "train":
            r["ledger"] = read(path.parent/"learning.json")
    require(len(records) == 381, "Incomplete experiment")
    for seed in plan["seeds"]:
        for j in ("J1", "J2"):
            for period in plan["periods"]:
                before, events, total = None, [], 0
                for i in range(30):
                    arm = 0 if i < 15 else period
                    r = by_key[f"train-{arm}-{seed}", 1000+i]
                    x = r["adapter"][j]
                    update = r["ledger"]["agents"].get(j, {})
                    if before is None:
                        before = x["initial"]
                    require(x["before"] == x["after"] == before, "Weight continuity")
                    before = update.get("after", before)
                    total += x["decisions"]
                    require(total == x["total"] and x["epsilon_end"] == plan["epsilon"][i], "Replay/exploration")
                    require(x["updates"] == max(0, i-15)*150, "Update count")
                    require(update.get("updates", 0) == max(0, i-14)*150, "Update budget")
                    events.extend(update.get("copies", []))
                    if i >= 15 or period == 250:
                        log.append(dict(seed=seed, light=j, arm=arm, episode=i+1, calls=x["calls"],
                                        random=x["random_actions"], epsilon=x["epsilon_end"],
                                        decisions=x["decisions"], censored=x["censored"],
                                        updates=update.get("updates", 0), copies=" ".join(map(str, update.get("copies", []))),
                                        loss=update.get("mean_loss"), after=before))
                require(events == list(range(period, 2251, period)), "Target events")
                for t in range(2000, 2012):
                    x = by_key[f"validation-{period}-{seed}", t]["adapter"][j]
                    require(x["before"] == x["after"] == before and x["updates"] == 2250 and
                            x["epsilon_end"] == x["random_actions"] == 0, "Frozen checkpoint")
            for t in (1015, 1016):
                a, b = [by_key[f"train-{p}-{seed}", t] for p in (250, 1000)]
                require(digest(folder/a["folder"]/"signals.csv") == digest(folder/b["folder"]/"signals.csv"),
                        "Arms differed before first target change")
    for name in plan["baselines"]:
        require(all((name, t) in by_key for t in range(2000, 2012)), "Missing baseline")
    return records, log


def summarize(records):
    output, effects = [], []
    for regime in ("light", "directional", "surge"):
        group = [r for r in records if r["stage"] == "validation" and r["regime"] == regime]
        traces = sorted({r["demand"] for r in group})
        seeds = sorted({r["seed"] for r in group if r["seed"]})
        lookup = {(r["arm"], r["seed"], r["demand"]):r for r in group}
        require(len(traces) == 4 and len(seeds) == 5 and len(lookup) == 52, "Block")
        for arm in ("native", "actuated", "pressure", "250", "1000"):
            sample = [r for r in group if r["arm"] == arm]
            row = dict(regime=regime, arm=arm, runs=len(sample),
                       failures=sum(x["status"] != "ok" for x in sample))
            for metric in (*METRICS, "forced_pct", "mean_green_s"):
                values = [r[metric] for r in sample]
                row[metric] = None if None in values else round(mean(values), 3)
            n = sum(r["red_heavier"] or 0 for r in sample)
            row["heavy_calls"] = n
            row["heavy_hold_pct"] = round(100*sum(r["held"] for r in sample)/n, 3) if n else None
            output.append(row)
        for arm in ("250", "1000"):
            for ref in (["1000"] if arm == "250" else []) + ["native", "actuated", "pressure"]:
                for metric in ("completion_pct", "forced_pct", "mean_delay_s", "worst_origin_mean_s"):
                    if metric.endswith("_s") and any(r["status"] != "ok" for r in group):
                        continue
                    matrix = [[lookup[arm,s,t][metric]-lookup[ref,s if ref=="1000" else "",t][metric]
                               for t in traces] for s in seeds]
                    delta, lo, hi = interval(matrix)
                    effects.append(dict(regime=regime, arm=arm, reference=ref, metric=metric,
                                        delta=delta, lower=lo, upper=hi))
    return output, effects


if __name__ == "__main__":
    records, log = collect(Path(sys.argv[1]))
    summary, effects = summarize(records)
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs", prefix="analysis6-"))
    export(dest/"episodes.csv", sorted(records, key=lambda x:(
        x["stage"] != "validation", x["demand"], str(x["seed"]), x["arm"])))
    export(dest/"learning.csv", log)
    export(dest/"summary.csv", summary)
    export(dest/"effects.csv", effects)
    print(dest)
    print((dest/"summary.csv").read_text())
