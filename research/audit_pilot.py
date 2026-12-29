"""Verify the standard/extended pilots and export trace-level evidence."""
import csv
import json
from pathlib import Path
from statistics import mean, stdev
import sys
import tempfile

from research.baseline import ROOT, digest
from research.demand import plan
from research.gate import matched
from research.pilot import POLICIES


def require(condition, detail):
    if not condition:
        raise ValueError(detail)


def verify_prefix(a, b, seconds):
    for name, count in (("signals.csv", 2 * seconds), ("queues.csv", seconds)):
        data = (a / name).read_bytes()
        require(data.count(b"\n") == count + 1 and (b / name).read_bytes().startswith(data),
                f"{a.name} differs in {name}")


def audit(short, long):
    batches = [json.loads((d / "pilot.json").read_text()) for d in (short, long)]
    require(batches[0]["gate"] == batches[1]["gate"] and batches[0]["gate"]["status"] == "passed", "Parity")
    for d, batch, limit in zip((short, long), batches, (2100, 6000)):
        require(batch["limit_s"] == limit, "Unexpected limit")
        cases = batch["cases"]
        require([(x["regime"], x["demand_seed"], x["seed"]) for x in cases] == list(plan()), "Plan")
        for x in cases:
            require(digest(d / x["route"]) == x["sha256"], "Demand changed")
            require(sorted(r["policy"] for r in x["runs"]) == sorted(POLICIES), "Policies")
            for r in x["runs"]:
                folder = d / r["folder"]
                require(json.loads((folder / "manifest.json").read_text()) == r, "Manifest")
                require(r["config"]["limit_s"] == limit and r["seed"] == x["seed"], "Config")
                require(r["inputs"][x["route"]] == x["sha256"], "Route mismatch")
                require(all(digest(folder / k) == v for k, v in r["inputs"].items()), "Inputs")
                require(not (r["teleports"] or r["collision_samples"]), "Incident")
    rows = []
    for a, b in zip(*(batch["cases"] for batch in batches)):
        matched(b["runs"], POLICIES)
        old = {r["policy"]: r for r in a["runs"]}
        fixed = next(r for r in b["runs"] if r["policy"] == "native")
        for r in b["runs"]:
            s = old[r["policy"]]
            for k in ("inputs", "seed", "python", "sumo", "arguments", "scheduled", "code",
                      "arrived_at_horizon", "arrived_at_2100", "approach_queues"):
                require(s[k] == r[k], "Changed " + k)
            require(dict(s["config"], limit_s=6000) == r["config"], "Changed config")
            require(s["end_s"] == min(r["end_s"], 2100), "End time")
            require(s["arrived"] == r["arrived_at_2100"] and
                    (s["status"] == "ok") == (s["unfinished"] == 0), "Accounting")
            verify_prefix(short / s["folder"], long / r["folder"], s["end_s"])
            row = dict(regime=b["regime"], demand_seed=b["demand_seed"], route_sha256=b["sha256"],
                       standard_status=s["status"], unfinished_2100=s["unfinished"],
                       delta_s=round(r["mean_delay_s"] - fixed["mean_delay_s"], 4))
            for k in ("policy seed scheduled arrived_at_horizon arrived_at_2100 end_s mean_delay_s "
                      "p95_delay_s mean_stopped_s worst_origin_mean_s p95_network_queue teleports "
                      "collision_samples wall_s").split():
                row[k] = r[k]
            row.update({k+"_delay_s": v["mean_s"] for k, v in r["origin_delay"].items()})
            row.update({k+"_p95_queue": v["p95"] for k, v in r["approach_queues"].items()})
            rows.append(row)
    return rows


if __name__ == "__main__":
    rows = audit(*(Path(x) for x in sys.argv[1:]))
    dest = Path(tempfile.mkdtemp(dir=ROOT / "runs", prefix="audit-")) / "paired.csv"
    with dest.open("x", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)
    print(dest)
    for regime in sorted({r["regime"] for r in rows}):
        for name in POLICIES:
            group = [r for r in rows if r["regime"] == regime and r["policy"] == name]
            delta = [r["delta_s"] for r in group]
            print(regime, name, *(round(mean(r[k] for r in group), 2) for k in
                  ("mean_delay_s", "delta_s", "p95_delay_s", "worst_origin_mean_s", "p95_network_queue")),
                  "paired SD", round(stdev(delta), 2), "wins", sum(x < 0 for x in delta))
    print("Latest arrival", max(r["end_s"] for r in rows))
