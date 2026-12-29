"""Exercise the learner interface with scripted and frozen random networks only."""
from collections import Counter
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET

import torch

from research.baseline import ROOT, INPUT, ROUTES
from research.ddqn import Agent, Interval, ACTIONS, encode, GAMMA
from research.evaluate import evaluate, save
from research.gate import parity
from research.signals import LIGHTS, Request
from research.verify_replay import verify_intervals


def cost(halted, pending):
    if pending < 0:
        raise ValueError("More departures than scheduled")
    return -(halted + pending)/100.


class Adapter:
    def __init__(self, route, scripted=False, seed=11):
        self.demand = Counter(int(v.get("depart").split(".")[0])
                              for v in ET.parse(route).findall("vehicle"))
        self.scripted, self.seed = scripted, seed
        self.policy_name = "scripted" if scripted else "untrained"

    def start(self, c, out, groups):
        self.out, self.groups = out, groups
        self.lanes = {k for group in groups.values() for k in group}
        self.init_agents()
        self.open = {}
        self.due = 0
        self.complete = False

    def init_agents(self):
        self.agents = {j: Agent(self.seed+i) for i, j in enumerate(LIGHTS)}

    def remember(self, j, step):
        self.agents[j].replay.append(step)

    def choose(self, j, state, request):
        return ACTIONS.index(request) if self.scripted else self.agents[j].choose(state)

    def act(self, j, clock, queues, counts, request):
        legal = clock.legal()
        if len(legal) < 2:
            return Request.SWITCH if legal == ("switch",) else Request.HOLD
        state = encode(j, clock, self.groups, queues, counts)
        if j in self.open:
            self.remember(j, self.open[j].close(state))
        action = self.choose(j, state, request)
        self.open[j] = Interval(state, action)
        return ACTIONS[action]

    def after_step(self, t, queues, r):
        self.due += self.demand[t]
        reward = cost(sum(queues[k] for k in self.lanes), self.due-r["departed"])
        for interval in self.open.values():
            interval.add(reward)
        self.complete = r["arrived"] == r["scheduled"]

    def finish(self):
        results = dict(seed=self.seed, scripted=self.scripted, gamma=GAMMA,
                       torch=torch.__version__, truncated=not self.complete)
        for j, agent in self.agents.items():
            if self.complete and j in self.open:
                agent.replay.append(self.open[j].close(None))
            # Truncation censors only the unresolved interval. Never invent a terminal.
            samples = list(agent.replay)
            if agent.updates or any(not torch.equal(p, q) for p, q in
                                    zip(agent.online.parameters(), agent.target.parameters())):
                raise RuntimeError("Preflight changed weights")
            with torch.no_grad():
                loss = agent.loss(samples).item() if samples else None
            results[j] = dict(decisions=len(samples), updates=agent.updates, diagnostic_loss=loss,
                              censored=int(not self.complete and j in self.open))
            save(self.out / (j + "-intervals.json"), [vars(s) for s in samples])
        return results


def main():
    torch.set_num_threads(1)
    path = Path(tempfile.mkdtemp(dir=ROOT / "runs", prefix="preflight-"))
    print(path, flush=True)
    route = INPUT / ROUTES
    base = evaluate(path, route, 42, "native")
    scripted = evaluate(path, route, 42, "scripted", adapter=Adapter(route, True))
    gate = parity(path, [base, scripted])
    print(gate)
    frozen = evaluate(path, route, 42, "untrained", 6000, Adapter(route))
    if frozen["status"] != "ok":
        raise RuntimeError(frozen["error"])
    print(frozen["adapter"])
    verified = {r["policy"]: verify_intervals(path / r["folder"], r) for r in (scripted, frozen)}
    print(verified)
    save(path / "preflight.json", dict(gate=gate, scripted=scripted, frozen=frozen, verified=verified))


if __name__ == "__main__":
    main()
