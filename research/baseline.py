"""Run a fixed-time SUMO diagnostic with the archived two-signal demand."""
import argparse
import hashlib
import json
import math
import os
from pathlib import Path
import platform
import shutil
import statistics
import sys
import tempfile
import xml.etree.ElementTree as ET

ROOT = Path(__file__).resolve().parents[1]
INPUT = ROOT / "scenarios/two_signals"
NET, ADD, ROUTES = "network2.net.xml", "network2.add.xml", "Network2_episode_1.rou.xml"
HORIZON, LIMIT = 1500, 2100


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def summarize(trips, demand):
    if not demand or len(trips) != len(demand) or {t["id"] for t in trips} != demand:
        raise ValueError("Incomplete, unexpected or duplicate trip IDs")
    if any(float(t["arrival"]) < 0 for t in trips):
        raise ValueError("Unfinished trip")
    delays = sorted(float(t["timeLoss"]) + float(t["departDelay"]) for t in trips)
    return {
        "completed": len(trips),
        "mean_delay_s": round(statistics.mean(delays), 4),
        "p95_delay_s": round(delays[math.ceil(0.95 * len(delays)) - 1], 4),
        "mean_stopped_s": round(statistics.mean(float(t["waitingTime"]) for t in trips), 4),
    }


def run(seed=42):
    home = os.environ.get("SUMO_HOME")
    path = shutil.which("sumo") or (str(Path(home) / "bin/sumo.exe") if home else None)
    if not path or not Path(path).is_file():
        raise RuntimeError("Put SUMO on PATH or set SUMO_HOME")
    binary = Path(path).resolve()
    sys.path.insert(0, str(binary.parents[1] / "tools"))
    import traci
    import traci.constants as tc

    runs = ROOT / "runs"
    runs.mkdir(exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix=f"fixed-{seed}-", dir=runs))
    print("Artifacts:", out)
    for name in (NET, ADD, ROUTES):
        shutil.copyfile(INPUT / name, out / name)
    demand = [v.attrib["id"] for v in ET.parse(out / ROUTES).findall("vehicle")]
    if not demand or len(set(demand)) != len(demand):
        raise ValueError("Invalid vehicle list")
    result = dict(controller="SUMO static", seed=seed, python=platform.python_version(),
                  demand=len(demand), horizon_s=HORIZON, drain_limit_s=LIMIT,
                  inputs={n: digest(out / n) for n in (NET, ADD, ROUTES)})
    cmd = [str(binary), "-n", str(out / NET), "-r", str(out / ROUTES), "-a", str(out / ADD),
           "--seed", str(seed), "--step-length", "1", "--no-step-log", "--time-to-teleport", "-1",
           "--tripinfo-output", str(out / "trips.xml"), "--error-log", str(out / "sumo.log")]
    traci.start(cmd)
    try:
        result["sumo"] = traci.getVersion()[1]
        tls = sorted(traci.trafficlight.getIDList())
        detectors = sorted(traci.lanearea.getIDList())
        if tls != ["J1", "J2"] or len(detectors) != 8:
            raise ValueError("Unexpected topology")
        for d in detectors:
            traci.lanearea.subscribe(d, [tc.LAST_STEP_VEHICLE_ID_LIST])
        traci.simulation.subscribe([tc.VAR_ARRIVED_VEHICLES_NUMBER, tc.VAR_COLLIDING_VEHICLES_NUMBER,
                                    tc.VAR_TELEPORT_STARTING_VEHICLES_NUMBER])
        seen = set()
        arrivals = hits = collisions = teleports = 0
        for step in range(1, LIMIT + 1):
            traci.simulationStep()
            obs = traci.simulation.getSubscriptionResults()
            arrivals += obs[tc.VAR_ARRIVED_VEHICLES_NUMBER]
            collisions += obs[tc.VAR_COLLIDING_VEHICLES_NUMBER]
            teleports += obs[tc.VAR_TELEPORT_STARTING_VEHICLES_NUMBER]
            if step <= HORIZON:
                for d in detectors:
                    ids = traci.lanearea.getSubscriptionResults(d)[tc.LAST_STEP_VEHICLE_ID_LIST]
                    hits += len(ids)
                    seen.update((d, v) for v in ids)
            if step == HORIZON:
                result.update(arrived_at_horizon=arrivals, detector_vehicle_samples=hits,
                              distinct_detector_vehicle_pairs=len(seen))
            if step >= HORIZON and arrivals == len(demand):
                break
        result.update(end_s=step, collision_vehicle_samples=collisions, teleport_starts=teleports)
    finally:
        traci.close()
    trips = [t.attrib for t in ET.parse(out / "trips.xml").findall("tripinfo")]
    result.update(summarize(trips, set(demand)))
    if collisions or teleports:
        raise RuntimeError("Invalid run. Inspect SUMO log.")
    (out / "metrics.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--repeat", action="store_true", help="Verify identical metrics on a second run")
    args = parser.parse_args()
    first = run(args.seed)
    if args.repeat and run(args.seed) != first:
        raise RuntimeError("Same-seed metrics differ")
