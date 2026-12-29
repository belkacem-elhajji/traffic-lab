"""One decision per simulated second, for the validated J1/J2 network only."""
from dataclasses import dataclass
from enum import Enum
import xml.etree.ElementTree as ET

LIGHTS = ("J1", "J2")
STATES = ("GGgrrrGGgrrr", "yyyrrryyyrrr", "rrrGGgrrrGGg", "rrryyyrrryyy")
MIN_GREEN, MAX_GREEN, FIXED_GREEN, YELLOW = 30, 60, 42, 3


class Request(str, Enum):
    HOLD = "hold"
    SWITCH = "switch"


@dataclass(frozen=True)
class Decision:
    phase: int
    age: int
    requested: str
    legal: tuple[str, ...]
    applied: str
    next_phase: int


@dataclass
class Signal:
    """age counts completed seconds in the last observed phase."""
    phase: int = 0
    age: int = 0

    def legal(self):
        if self.phase % 2:
            return ()
        if self.age < MIN_GREEN:
            return ("hold",)
        if self.age >= MAX_GREEN:
            return ("switch",)
        return ("hold", "switch")

    def decide(self, request):
        if not isinstance(request, Request):
            raise ValueError("Expected an explicit Request")
        legal = self.legal()
        if self.phase % 2:
            action = "next_green" if self.age == YELLOW else "clearance"
        elif self.age >= MAX_GREEN:
            action = "forced_switch"
        elif request == Request.SWITCH and "switch" in legal:
            action = "switch"
        else:
            action = "hold"
        advance = action in {"switch", "forced_switch", "next_green"}
        return Decision(self.phase, self.age, request.value, legal, action,
                        (self.phase + int(advance)) % 4)

    def observe(self, decision, actual, state):
        if (decision.phase, decision.age) != (self.phase, self.age):
            raise ValueError("Stale decision")
        if actual != decision.next_phase or state != STATES[actual]:
            raise RuntimeError(f"Signal mismatch: {decision} observed {actual}, {state}")
        self.age = self.age + 1 if actual == self.phase else 1
        self.phase = actual


def validate_network(path):
    root = ET.parse(path)
    plans = root.findall("tlLogic")
    if sorted(x.get("id") for x in plans) != list(LIGHTS):
        raise ValueError("Unexpected programs")
    groups = {}
    for plan in plans:
        j = plan.get("id")
        phases = [(x.get("state"), float(x.get("duration"))) for x in plan.findall("phase")]
        if (phases != list(zip(STATES, (42, 3, 42, 3))) or plan.get("type") != "static"
                or float(plan.get("offset")) != 0):
            raise ValueError("Unknown clearance plan")
        links = root.findall(f"connection[@tl='{j}']")
        if sorted(int(link.get("linkIndex")) for link in links) != list(range(12)):
            raise ValueError("Unexpected links")
        for phase in (0, 2):
            by_lane = {}
            for link in links:
                if STATES[phase][int(link.get("linkIndex"))] in "Gg":
                    src = link.get("from") + "_" + link.get("fromLane")
                    dst = link.get("to") + "_" + link.get("toLane")
                    by_lane.setdefault(src, []).append(dst)
            if sorted(map(len, by_lane.values())) != [3, 3]:
                raise ValueError("Unsupported turning movements")
            groups[j, phase] = by_lane
    return groups


def policy(name, clock, j, groups, queues, counts):
    """Same pre-step snapshot for both lights. No future arrival information."""
    if name not in ("scripted", "actuated", "pressure"):
        raise ValueError(name)
    if clock.phase % 2:
        return Request.HOLD
    if name == "scripted":
        switch = clock.age >= FIXED_GREEN
    else:
        current = groups[j, clock.phase]
        other = groups[j, 2 - clock.phase]
        if name == "actuated":
            # Queue call on red, gap on green. Counts cover whole approach lanes.
            switch = any(queues[lane] for lane in other) and not any(counts[lane] for lane in current)
        else:
            def pressure(group):
                # Equal turn proportions. Charge each incoming lane exactly once.
                return sum(queues[lane] - sum(queues[d] for d in exits) / len(exits)
                           for lane, exits in group.items())
            switch = pressure(other) > pressure(current)
    return Request.SWITCH if switch else Request.HOLD
