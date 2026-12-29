"""Isolated simulation and scoring. One trace, one seed, one controller per run."""
import csv
import json
import math
import os
import platform
import shutil
import statistics
import subprocess
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
from pathlib import Path

from research.baseline import ROOT, INPUT, NET, ADD, ROUTES, HORIZON, LIMIT, digest, summarize
from research.signals import (Signal, Request, LIGHTS, MIN_GREEN, MAX_GREEN, YELLOW,
                              FIXED_GREEN, validate_network, policy)


def save(path, data):
    path.write_text(json.dumps(data, indent=2, allow_nan=False) + "\n", encoding="utf-8")


def setup():
    binary = Path(shutil.which("sumo") or Path(os.environ["SUMO_HOME"]) / "bin/sumo.exe").resolve()
    sys.path.insert(0, str(binary.parents[1] / "tools"))
    return binary


def p95(values):
    return sorted(values)[math.ceil(.95 * len(values)) - 1]


def score(trips, origins, r):
    done = [t for t in trips if float(t["arrival"]) >= 0]
    r["finished"] = len(done)
    r["unfinished"] = len(origins) - len(done)
    r["unserved_ids"] = sorted(set(origins) - {t["id"] for t in done})
    if r["teleports"] or r["collision_samples"] or r["unfinished"]:
        raise ValueError("Invalid run: incomplete service, teleport or collision")
    if len(origins) != r["scheduled"] or len(done) != len(trips) or r["arrived"] != len(done):
        raise ValueError("Trip accounting mismatch")
    stats = summarize(done, set(origins))
    by_origin = {}
    for trip in done:
        delay = float(trip["timeLoss"]) + float(trip["departDelay"])
        if not math.isfinite(delay) or delay < 0:
            raise ValueError("Invalid delay")
        by_origin.setdefault(origins[trip["id"]], []).append(delay)
    stats["origin_delay"] = {k: dict(n=len(v), mean_s=round(statistics.mean(v), 4),
                                      p95_s=p95(v)) for k, v in sorted(by_origin.items())}
    stats["worst_origin_mean_s"] = max(x["mean_s"] for x in stats["origin_delay"].values())
    r.update(stats)


def observed_lanes(groups):
    incoming = {lane for group in groups.values() for lane in group}
    outgoing = {lane for group in groups.values() for exits in group.values() for lane in exits}
    return sorted(incoming | outgoing)


def simulate(c, tc, out, r, adapter=None):
    groups = validate_network(out / NET)
    clocks = {j: Signal() for j in LIGHTS}
    native = r["policy"] == "native"
    tls = c.trafficlight
    lanes = sorted({lane for group in groups.values() for lane in group})
    for j in LIGHTS:
        if tls.getPhase(j) != 0 or tls.getSpentDuration(j) != 0:
            raise ValueError("Initial clock mismatch")
        tls.subscribe(j, [tc.TL_CURRENT_PHASE, tc.TL_RED_YELLOW_GREEN_STATE])
    for lane in observed_lanes(groups):
        c.lane.subscribe(lane, [tc.LAST_STEP_VEHICLE_HALTING_NUMBER, tc.LAST_STEP_VEHICLE_NUMBER])
    c.simulation.subscribe([tc.VAR_ARRIVED_VEHICLES_NUMBER, tc.VAR_DEPARTED_VEHICLES_NUMBER,
                            tc.VAR_COLLIDING_VEHICLES_NUMBER, tc.VAR_TELEPORT_STARTING_VEHICLES_NUMBER])
    r.update(arrived=0, departed=0, collision_samples=0, teleports=0)
    if adapter is not None:
        if adapter.policy_name != r["policy"]:
            raise ValueError("Adapter policy label mismatch")
        adapter.start(c, out, groups)
    history = {lane: [] for lane in lanes}
    queues = counts = dict.fromkeys(observed_lanes(groups), 0)
    with (out / "signals.csv").open("w", newline="") as fp, (out / "queues.csv").open("w", newline="") as fq:
        log, qlog = csv.writer(fp), csv.writer(fq)
        log.writerow(["t", "light", "previous", "age_before", "requested", "legal", "applied", "actual", "state"])
        qlog.writerow(["end_s", *lanes])
        for t in range(r["config"]["limit_s"]):
            # All actions use the observation at t, before changing either light.
            decisions = {}
            for j, clock in clocks.items():
                rule = "scripted" if native or adapter is not None else r["policy"]
                request = policy(rule, clock, j, groups, queues, counts)
                if adapter is not None:
                    request = adapter.act(j, clock, queues, counts, request)
                decisions[j] = clock.decide(request)
            if not native:
                for j, d in decisions.items():
                    if d.next_phase != d.phase:
                        tls.setPhase(j, d.next_phase)
                    elif d.phase % 2 == 0 and d.age == FIXED_GREEN - 1:
                        # Keep the built-in timer from silently ending a held green.
                        tls.setPhaseDuration(j, MAX_GREEN - d.age + 1)
            c.simulationStep()
            actual = tls.getAllSubscriptionResults()
            for j, d in decisions.items():
                phase = actual[j][tc.TL_CURRENT_PHASE]
                state = actual[j][tc.TL_RED_YELLOW_GREEN_STATE]
                log.writerow([t, j, d.phase, d.age, "passive" if native else d.requested,
                              "|".join(d.legal), "native" if native else d.applied, phase, state])
                clocks[j].observe(d, phase, state)
            samples = c.lane.getAllSubscriptionResults()
            counts = {k: samples[k][tc.LAST_STEP_VEHICLE_NUMBER] for k in samples}
            queues = {k: samples[k][tc.LAST_STEP_VEHICLE_HALTING_NUMBER] for k in samples}
            qlog.writerow([t+1, *(queues[k] for k in lanes)])
            obs = c.simulation.getSubscriptionResults()
            r["arrived"] += obs[tc.VAR_ARRIVED_VEHICLES_NUMBER]
            r["departed"] += obs[tc.VAR_DEPARTED_VEHICLES_NUMBER]
            r["collision_samples"] += obs[tc.VAR_COLLIDING_VEHICLES_NUMBER]
            r["teleports"] += obs[tc.VAR_TELEPORT_STARTING_VEHICLES_NUMBER]
            if adapter is not None and hasattr(adapter, "after_step"):
                adapter.after_step(t, queues, r)
            if t < HORIZON:
                for k in lanes:
                    history[k].append(queues[k])
            if t+1 == HORIZON:
                r.update(arrived_at_horizon=r["arrived"], departed_at_horizon=r["departed"])
            if t+1 == LIMIT or (t+1 < LIMIT and r["arrived"] == r["scheduled"]):
                r["arrived_at_2100"] = r["arrived"]
            if t+1 >= HORIZON and r["arrived"] == r["scheduled"]:
                break
    if adapter is not None:
        r["adapter"] = adapter.finish()
    r["end_s"] = t + 1
    r["approach_queues"] = {k: {"p95": p95(v), "max": max(v), "halted_vehicle_s": sum(v)}
                            for k, v in history.items()}
    r["p95_network_queue"] = p95([sum(row) for row in zip(*history.values())])


def evaluate(parent, route, seed, name, limit=LIMIT, adapter=None):
    out = Path(tempfile.mkdtemp(prefix=name+"-", dir=parent))
    start = time.monotonic()
    r = dict(policy=name, status="started", folder=out.name, seed=seed, python=platform.python_version(),
             config=dict(horizon_s=HORIZON, limit_s=limit, warmup_s=0, step_s=1, teleport_timeout=-1,
                         min_green=MIN_GREEN, max_green=MAX_GREEN, yellow=YELLOW, fixed_green=FIXED_GREEN))
    save(out / "manifest.json", r)
    try:
        binary = setup()
        import traci
        import traci.constants as tc
        from sumolib.miscutils import getFreeSocketPort

        for src in (INPUT / NET, INPUT / ADD, route):
            shutil.copyfile(src, out / src.name)
        r["inputs"] = {p.name: digest(p) for p in (out / NET, out / ADD, out / route.name)}
        r["code"] = {p.name: digest(p) for p in sorted((ROOT / "research").glob("*.py"))}
        vehicles = ET.parse(out / route.name).findall("vehicle")
        origins = {v.get("id"): v.find("route").get("edges").split()[0] for v in vehicles}
        if not vehicles or len(vehicles) != len(origins):
            raise ValueError("Empty or duplicate demand")
        r["scheduled"] = len(vehicles)
        port = getFreeSocketPort()
        cmd = [str(binary), "-n", NET, "-r", route.name, "-a", ADD, "--seed", str(seed),
               "--step-length", "1", "--no-step-log", "--time-to-teleport", "-1",
               "--tripinfo-output", "trips.xml", "--tripinfo-output.write-unfinished",
               "--remote-port", str(port)]
        r["arguments"] = cmd[1:-2]
        with (out / "sumo.log").open("w") as log:
            proc = subprocess.Popen(cmd, cwd=out, stdout=log, stderr=subprocess.STDOUT)
            try:
                time.sleep(.35)  # Allow SUMO to bind before the first Windows connection attempt.
                c = traci.connect(port, host="127.0.0.1", proc=proc, numRetries=15, waitBetweenRetries=.2)
                try:
                    r["sumo"] = c.getVersion()[1]
                    simulate(c, tc, out, r, adapter)
                finally:
                    c.close()
            finally:
                if proc.poll() is None:
                    proc.terminate()
                    proc.wait()
        if proc.returncode:
            raise RuntimeError(f"SUMO exited with {proc.returncode}")
        trips = [x.attrib for x in ET.parse(out / "trips.xml").findall("tripinfo")]
        score(trips, origins, r)
        r["status"] = "ok"
    except Exception as exc:
        r.update(status="failed", error=repr(exc))
    finally:
        r["wall_s"] = round(time.monotonic()-start, 3)
        save(out / "manifest.json", r)
    print(route.stem, name, r["status"], r.get("error", r.get("mean_delay_s")), r["wall_s"], flush=True)
    return r
