"""Reject unmatched pairs and enforce historical static parity before comparisons."""
import csv
import json
from pathlib import Path
import xml.etree.ElementTree as ET

from research.baseline import ROOT, INPUT, ROUTES, digest
from research.evaluate import evaluate, save


def matched(rows, names):
    if sorted(r["policy"] for r in rows) != sorted(names):
        raise ValueError("Missing or repeated policy")
    for r in rows:
        if r["status"] != "ok":
            raise ValueError(f"{r['policy']} failed: {r.get('error')}")
        for key in ("seed", "inputs", "config", "code", "arguments", "scheduled", "sumo", "python"):
            if r[key] != rows[0][key]:
                raise ValueError("Unmatched " + key)


def parity(folder, rows):
    matched(rows, ["native", "scripted"])
    fixture = json.loads((ROOT / "results/fixed-42.json").read_text())
    with (ROOT / "results/fixed-42-trips.csv").open(newline="") as fp:
        expected = {r["id"]: r for r in csv.DictReader(fp)}
    observed = []
    for r in rows:
        for key in ("seed", "sumo", "inputs", "mean_delay_s", "p95_delay_s", "mean_stopped_s",
                    "arrived_at_horizon", "end_s", "completed"):
            if r[key] != fixture[key]:
                raise ValueError("Diagnostic mismatch: " + key)
        run = folder / r["folder"]
        trips = {t.get("id"): t.attrib for t in ET.parse(run / "trips.xml").findall("tripinfo")}
        if trips.keys() != expected.keys():
            raise ValueError("Different trip IDs")
        for vid, trip in expected.items():
            if any(trips[vid][k] != v for k, v in trip.items()):
                raise ValueError("Trip mismatch: " + vid)
        with (run / "signals.csv").open(newline="") as fp:
            trace = [(x["t"], x["light"], x["actual"], x["state"]) for x in csv.DictReader(fp)]
        if len(trace) != 2 * r["end_s"]:
            raise ValueError("Incomplete trace")
        observed.append((trips, trace, digest(run / "queues.csv")))
    if observed[0] != observed[1]:
        raise ValueError("Scripted and passive traces differ")
    return dict(trips=len(expected), phase_samples=len(trace), queue_hash=observed[0][2], status="passed")


def check(folder):
    rows = [evaluate(folder, INPUT / ROUTES, 42, p) for p in ("native", "scripted")]
    gate = parity(folder, rows)
    save(folder / "gate.json", gate)
    print(gate, flush=True)
    return gate
