"""Audit one complete five-seed pilot and export paired validation summaries."""
import csv
import json
from pathlib import Path
import random
from statistics import mean
import sys
import xml.etree.ElementTree as ET
import tempfile

from research.baseline import ROOT, digest

METRICS = ("mean_delay_s", "p95_delay_s", "worst_origin_mean_s", "mean_stopped_s",
           "p95_network_queue", "completion_pct", "unfinished")


def require(ok, message):
    if not ok:
        raise ValueError(message)


def read(path):
    return json.loads(path.read_text())


def export(path, rows):
    with path.open("x", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def interval(matrix, draws=5000):
    """Crossed bootstrap. Reuse each sampled trace across all sampled model seeds."""
    rng = random.Random(731)
    n, m = len(matrix), len(matrix[0])
    draws_out = []
    for _ in range(draws):
        seeds = rng.choices(range(n), k=n)
        traces = rng.choices(range(m), k=m)
        draws_out.append(sum(matrix[s][t] for s in seeds for t in traces)/(n*m))
    draws_out.sort()
    return [round(v, 3) for v in (mean(map(mean, matrix)), draws_out[int(.025*draws)],
                                  draws_out[int(.975*draws)])]


def collect(folder):
    plan = read(folder/"plan.json")
    done = read(folder/"complete.json")
    require(digest(folder/"plan.json") == done["plan_hash"], "Plan hash")
    cases = {c["seed"]: c for c in plan["cases"]}
    seeds = plan["seeds"]
    require(seeds == [11, 23, 37, 53, 71] and len(cases) == 42, "Wrong experiment")
    policies = plan["baselines"] + [f"ddqn-{s}" for s in seeds]
    require(policies == done["policies"], "Missing validation policies")
    index = {}
    failed = []
    for path in folder.glob("*/manifest.json"):
        r = read(path)
        if r["seed"] == 42:
            continue
        c = cases[r["seed"]]
        key = (r["policy"], c["demand"])
        require(key not in index and r["status"] in ("ok", "failed"), str(key))
        require(r["inputs"] == {**plan["inputs"], c["route"]: c["sha256"]}, "Wrong inputs")
        require(r["code"] == plan["code"] and r["config"]["limit_s"] == 6000, "Code/config")
        require(not r["teleports"] and not r["collision_samples"], "Incident")
        if r["status"] == "failed":
            require(r["unfinished"] > 0 and "mean_delay_s" not in r, "Invalid failure")
            failed.append(r["folder"])
        index[key] = r
    require(len(index) == 246 and sorted(failed) == sorted(done["failures"]), "Missing runs")
    records, learning = [], []
    for c in cases.values():
        names = [f"train-{s}" for s in seeds] if c["split"] == "train" else policies
        block = [index[name, c["demand"]] for name in names]
        for r in block:
            for k in ("config", "inputs", "scheduled", "arguments", "python", "sumo", "seed"):
                require(r[k] == block[0][k], "Unmatched "+k)
            r["completion_pct"] = 100*r["arrived_at_horizon"]/r["scheduled"]
            row = dict(split=c["split"], regime=c["regime"], demand=c["demand"], sumo_seed=c["seed"],
                       route_sha256=c["sha256"], policy=r["policy"], status=r["status"])
            for k in ("scheduled", "arrived_at_horizon", "end_s", *METRICS, "teleports", "collision_samples", "wall_s"):
                row[k] = r.get(k)
            for j in ("J1", "J2"):
                agent = r.get("adapter", {}).get(j, {})
                for k in ("decisions", "censored", "updates", "total", "epsilon_end", "mean_loss", "after"):
                    row[j+"_"+k] = agent.get(k)
            row["pending_insertion"] = r["scheduled"] - r["departed"]
            row["on_road"] = r["departed"] - r["arrived"]
            row["last_arrival_s"] = None
            if r["unfinished"]:
                trips = ET.parse(folder/r["folder"]/"trips.xml").findall("tripinfo")
                row["last_arrival_s"] = max(float(t.get("arrival")) for t in trips)
                require(row["on_road"] + row["pending_insertion"] == r["unfinished"], "Missing trips")
            for j in ("J1", "J2"):
                row[j+"_mean_green"] = row[j+"_max_releases"] = row[j+"_switches"] = None
            if c["split"] == "validation":
                greens = {"J1": [], "J2": []}
                with (folder/r["folder"]/"signals.csv").open(newline="") as fp:
                    for tick in csv.DictReader(fp):
                        if int(tick["previous"]) % 2 == 0 and tick["actual"] != tick["previous"]:
                            greens[tick["light"]].append(int(tick["age_before"]))
                for j, durations in greens.items():
                    require(min(durations) >= 30 and max(durations) <= 60, "Illegal green")
                    row[j+"_mean_green"] = round(mean(durations), 3)
                    row[j+"_max_releases"] = durations.count(60)
                    row[j+"_switches"] = len(durations)
            records.append(row)
    for seed in seeds:
        for j in ("J1", "J2"):
            history = [index[f"train-{seed}", t]["adapter"][j] for t in range(1000, 1030)]
            last = history[-1]
            require(history[0]["before"] == last["initial"] != last["after"], "Initialization")
            require(all(x["after"] == y["before"] for x, y in zip(history, history[1:])), "Checkpoint drift")
            require(sum(r["decisions"] for r in history) == last["total"], "Replay count")
            require(last["updates"] == max(0, last["total"]//4-511), "Update schedule")
            for t in range(2000, 2012):
                v = index[f"ddqn-{seed}", t]["adapter"][j]
                require(v["epsilon_end"] == 0 and v["updates"] == last["updates"] and
                        v["before"] == v["after"] == last["after"], "Validation drift")
            learning.append(dict(seed=seed, light=j, decisions=last["total"], updates=last["updates"],
                                 hard_copies=last["updates"]//plan["sync"], epsilon=last["epsilon_end"],
                                 censored=sum(r["censored"] for r in history),
                                 initial=last["initial"], final=last["after"]))
    require(len({x["initial"] for x in learning}) == 10, "Reused initialization")
    return records, learning


def summarize(records):
    rows = [r for r in records if r["split"] == "validation"]
    summary, effects = [], []
    for regime in ("light", "directional", "surge"):
        group = [r for r in rows if r["regime"] == regime]
        traces = sorted({r["demand"] for r in group})
        pairs = {(r["policy"], r["demand"]): r for r in group}
        models = sorted({r["policy"] for r in group if r["policy"].startswith("ddqn")})
        complete = all(r["status"] == "ok" for r in group)
        for label in ("native", "actuated", "pressure", "ddqn"):
            sample = [r for r in group if r["policy"].split("-")[0] == label]
            row = dict(regime=regime, policy=label, runs=len(sample),
                       failures=sum(r["status"] != "ok" for r in sample))
            for metric in METRICS:
                values = [r[metric] for r in sample]
                row[metric] = None if None in values else round(mean(values), 3)
            summary.append(row)
        for baseline in ("native", "actuated", "pressure"):
            for metric in ("mean_delay_s", "worst_origin_mean_s", "completion_pct"):
                if not complete and metric != "completion_pct":
                    continue
                matrix = [[pairs[p,t][metric]-pairs[baseline,t][metric] for t in traces] for p in models]
                delta, lo, hi = interval(matrix)
                effects.append(dict(regime=regime, baseline=baseline, metric=metric, delta=delta,
                                    lower=lo, upper=hi))
    return summary, effects


if __name__ == "__main__":
    folder = Path(sys.argv[1])
    records, learning = collect(folder)
    summary, effects = summarize(records)
    out = Path(tempfile.mkdtemp(dir=ROOT/"runs", prefix="phase5-analysis-"))
    for name, rows in (("episodes", records), ("agents", learning),
                       ("validation", summary), ("effects", effects)):
        export(out/(name+".csv"), rows)
    print(out)
    print((out/"validation.csv").read_text())
