"""Explicit development splits. Final test demand stays sealed."""
from pathlib import Path
import random
import xml.etree.ElementTree as ET
from research.baseline import HORIZON, INPUT, NET, digest

SPLITS = {"pilot": (100, 199), "train": (1000, 1999),
          "validation": (2000, 2999), "test": (3000, 3999)}
REGIMES = ("light", "directional", "surge")
ORIGINS = ("E0", "-E2", "-E3", "-E4", "-E5", "-E6")


def plan():
    for index, regime in enumerate(REGIMES):
        for replicate in range(4):
            seed = 100 + 10 * index + replicate
            yield regime, seed, seed + 10000


def rate(regime, origin, t):
    if regime == "light":
        return .04
    if regime == "directional":
        return {"E0": .34, "-E6": .11}.get(origin, .045)
    if regime == "surge":
        return .26 if 375 <= t < 1125 else .06
    raise ValueError(regime)


def paths():
    # Simple routes from external entry to external exit, no U-turns.
    links = {}
    for link in ET.parse(INPUT / NET).findall("connection[@tl]"):
        links.setdefault(link.get("from"), []).append(link.get("to"))
    routes = {}
    for origin in ORIGINS:
        options = []
        for edge in links[origin]:
            if edge in links:
                options.extend((origin, edge, dest) for dest in links[edge])
            else:
                options.append((origin, edge))
        if len(set(options)) != 5:
            raise ValueError("Unexpected topology")
        routes[origin] = sorted(options)
    return routes


def generate(folder: Path, regime, seed, split="pilot"):
    if split not in ("pilot", "train", "validation") or not SPLITS[split][0] <= seed <= SPLITS[split][1]:
        raise ValueError("Demand outside permitted split")
    rng = random.Random(seed)
    options = paths()
    root = ET.Element("routes")
    for t in range(HORIZON):
        for i, origin in enumerate(ORIGINS):
            if rng.random() < rate(regime, origin, t):
                vehicle = ET.SubElement(root, "vehicle", id=f"v{t}_{i}", depart=str(t))
                ET.SubElement(vehicle, "route", edges=" ".join(rng.choice(options[origin])))
    ET.indent(root)
    route = folder / f"{regime}-{seed}.rou.xml"
    with route.open("xb") as fp:
        ET.ElementTree(root).write(fp, encoding="utf-8", xml_declaration=True)
    return route, digest(route)
