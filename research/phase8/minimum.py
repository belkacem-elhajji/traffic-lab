"""Post-hoc control. Verify that shorter cycles explain repeated trajectories."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import csv
import tempfile
import sys

from research.baseline import ROOT, digest
from research.phase6.pilot import configure
from research.reporting.phase5 import export, read, require
from research.signals import LIGHTS, Request


class Minimum:
    policy_name = "fixed30"

    def start(self, c, out, groups):
        pass

    def act(self, j, clock, queues, counts, request):
        return Request.SWITCH if "switch" in clock.legal() else Request.HOLD

    def finish(self):
        return {"truncated":False}


def run(folder, case, plan):
    # The original rollout verifier expects learner intervals. This is a fixed control.
    from research.evaluate import evaluate
    from research.train import timeout_only
    route = folder.parent / plan["origin"] / case["route"]
    require(digest(route) == case["sha256"], "Demand drift")
    r = evaluate(folder, route, case["seed"], "fixed30", plan["limit"], Minimum())
    require(r["status"]=="ok" or timeout_only(r), "Unexpected incident")
    return r


def trace(folder):
    with (folder/"signals.csv").open(newline="") as fp:
        return [(x["t"],x["light"],x["actual"],x["state"]) for x in csv.DictReader(fp)]


def main(origin):
    plan = read(origin/"plan.json")
    plan["origin"] = origin.name
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs", prefix="fixed30-"))
    print(dest, flush=True)
    with ProcessPoolExecutor(4, initializer=configure) as pool:
        jobs = [pool.submit(run, dest, c, plan) for c in plan["cases"] if c["split"]=="validation"]
        fixed = {r["seed"]:r for r in (job.result() for job in jobs)}
    require(len(fixed) == 12, "Missing baseline")
    rows = []
    baseline = {k:trace(dest/r["folder"]) for k,r in fixed.items()}
    for path in sorted(origin.glob("validation-*/manifest.json")):
        r = read(path)
        b = fixed[r["seed"]]
        for field in ("scheduled","inputs","config","code","arguments","sumo","python","seed"):
            require(r[field] == b[field], "Mismatched "+field)
        equal = trace(path.parent) == baseline[r["seed"]]
        if equal:
            require(digest(path.parent/"queues.csv") == digest(dest/b["folder"]/"queues.csv")
                    and b.get("mean_delay_s") == r.get("mean_delay_s"), "Outcome drift")
        row = dict(policy=r["policy"], demand=r["seed"]-10000, same_signals=int(equal),
                   fixed_status=b["status"], fixed_delay=b.get("mean_delay_s"),
                   fixed_completion=100*b["arrived_at_horizon"]/b["scheduled"],
                   fixed_worst=b.get("worst_origin_mean_s"), learned_delay=r.get("mean_delay_s"))
        for j in LIGHTS:
            samples = read(path.parent/(j+"-intervals.json"))
            for age in ("all","last"):
                subset = [s for s in samples if age=="all" or s["state"][-1] == 29/30]
                row[j+"_"+age+"_decisions"] = len(subset)
                row[j+"_"+age+"_switch"] = sum(x["action"] for x in subset)
        rows.append(row)
    require(len(rows) == 120, "Missing evaluations")
    export(dest/"fixed30.csv",rows)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
