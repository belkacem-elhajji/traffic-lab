"""Independently verify completed decision replay from SUMO trip and signal logs."""
from collections import Counter
import csv
import json
import math
import xml.etree.ElementTree as ET

from research.signals import LIGHTS


def verify_intervals(folder, run):
    if run["status"] != "ok" or run["adapter"]["truncated"]:
        raise ValueError("Requires completed preflight")
    trips = ET.parse(folder / "trips.xml").findall("tripinfo")
    scheduled, inserted = Counter(), Counter()
    for trip in trips:
        start = float(trip.get("depart"))
        inserted[round(start)] += 1
        scheduled[round(start - float(trip.get("departDelay")))] += 1
    pending = 0
    rewards = []
    with (folder / "queues.csv").open(newline="") as fp:
        for t, row in enumerate(csv.DictReader(fp)):
            pending += scheduled[t] - inserted[t]
            if int(row.pop("end_s")) != t+1 or pending < 0:
                raise ValueError("Queue timeline mismatch")
            rewards.append(-(sum(map(int, row.values())) + pending)/100)
    if pending or len(rewards) != run["end_s"] or len(trips) != run["scheduled"]:
        raise ValueError("Incomplete timeline")
    decisions = {j: [] for j in LIGHTS}
    with (folder / "signals.csv").open(newline="") as fp:
        for row in csv.DictReader(fp):
            age, phase = int(row["age_before"]), int(row["previous"])
            if phase in (0, 2) and 30 <= age < 60:
                if row["legal"] != "hold|switch" or row["requested"] != row["applied"]:
                    raise ValueError("Decision mask mismatch")
                decisions[row["light"]].append(row)
    summary = {}
    for j, choices in decisions.items():
        samples = json.loads((folder / (j + "-intervals.json")).read_text())
        if len(samples) != len(choices) or not choices:
            raise ValueError("Missing or extra decision")
        for i, (row, sample) in enumerate(zip(choices, samples)):
            t = int(row["t"])
            last = i+1 == len(choices)
            end = len(rewards) if last else int(choices[i+1]["t"])
            following = None if last else samples[i+1]["state"]
            expected = sum(r * run["adapter"]["gamma"]**k for k, r in enumerate(rewards[t:end]))
            phase = int(row["previous"])
            timing = [float(phase == 0), float(phase == 2), (int(row["age_before"])-30)/30]
            if (sample["action"] != ("hold", "switch").index(row["applied"])
                    or sample["state"][-3:] != timing or sample["seconds"] != end-t
                    or sample["successor"] != following
                    or not math.isclose(sample["reward"], expected, abs_tol=1e-8)):
                raise ValueError(f"{j} replay mismatch at second {t}")
        summary[j] = dict(decisions=len(samples), covered_seconds=sum(s["seconds"] for s in samples))
    return summary
