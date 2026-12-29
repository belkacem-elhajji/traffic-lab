"""Paired CPU-only pilot of hard target copy frequency, separate from Phase 5."""
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import random
import statistics
import tempfile
import time

import torch

from research.baseline import ROOT, INPUT, NET, ADD, digest
from research.ddqn import BATCH, GAMMA, SYNC
from research.demand import generate, REGIMES
from research.evaluate import evaluate, save
from research.gate import check
from research.signals import LIGHTS
from research.train import BASELINES, SEEDS, LIMIT, Episode, Pair, timeout_only, weights
from research.verify_replay import verify_intervals

PERIODS = (250, 1000)
STEPS = 150
BUDGET = 345


def require(ok, message):
    if not ok:
        raise ValueError(message)


def exploration(index):
    """15 warm-up episodes, then .80 to .05 over 12 episode boundaries."""
    return 1. if index < 15 else max(.05, .8 - .75 * (index-15)/12)


def optimize(agent, period, steps, deadline):
    require(period in PERIODS and SYNC == 1000, "Unsupported interval")
    events, losses = [], []

    def record(module, incompatible):
        require(all(torch.equal(p, q) for p, q in zip(module.parameters(), agent.online.parameters())),
                "Target copy mismatch")
        events.append(agent.updates)

    hook = agent.target.register_load_state_dict_post_hook(record)
    start = agent.updates
    try:
        for _ in range(steps):
            if time.monotonic() >= deadline:
                raise TimeoutError("Training budget reached")
            losses.append(agent.update())
            # Agent.update already copies at multiples of 1000 in both arms.
            if agent.updates % period == 0 and agent.updates % SYNC:
                agent.target.load_state_dict(agent.online.state_dict())
    finally:
        hook.remove()
    require(events == [x for x in range(start+1, start+steps+1) if x % period == 0], "Copy schedule")
    return dict(copies=events, updates=agent.updates, mean_loss=statistics.mean(losses),
                after=weights(agent))


class Trial(Episode):
    def __init__(self, route, pair, phase, index, period):
        super().__init__(route, pair, phase != "validation")
        self.policy_name = f"{phase}-{period}-{pair.seed}"
        self.eps = exploration(index) if self.training else 0.
        self.random_count = dict.fromkeys(LIGHTS, 0)
        self.calls = dict.fromkeys(LIGHTS, 0)
        self.streams = {j: random.Random(f"{pair.seed}/{j}/{index}") for j in LIGHTS}

    def remember(self, j, step):
        self.samples[j].append(step)
        if self.training:
            self.agents[j].replay.append(step)
            self.pair.count[j] += 1

    def choose(self, j, state, request):
        self.calls[j] += 1
        rng = self.streams[j]
        if self.training and rng.random() < self.eps:
            self.random_count[j] += 1
            return rng.randrange(2)
        return self.agents[j].choose(state)

    def finish(self):
        info = super().finish()
        for j in LIGHTS:
            info[j].update(epsilon_end=self.eps, random_actions=self.random_count[j], calls=self.calls[j])
            require(self.calls[j] == info[j]["decisions"] + info[j]["censored"], "Missing decision")
            require(info[j]["before"] == info[j]["after"], "Changed during rollout")
        return info


def configure():
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)


def freeze(folder):
    cases = []
    for split, first, n in (("train", 1000, 30), ("validation", 2000, 12)):
        for i in range(n):
            regime = REGIMES[i % 3]
            route, sha = generate(folder, regime, first+i, split)
            cases.append(dict(index=i, split=split, regime=regime, demand=first+i, seed=10000+first+i,
                              route=route.name, sha256=sha))
    plan = dict(cases=cases, seeds=SEEDS, periods=PERIODS, baselines=BASELINES, limit=LIMIT,
                epsilon=[exploration(i) for i in range(30)], validation_epsilon=0, batch=BATCH,
                gamma=GAMMA, lr=.0003, warmup=15, updates_per_episode=STEPS, budget_per_seed_s=BUDGET,
                workers=5, torch=str(torch.__version__), inputs={k: digest(INPUT/k) for k in (NET, ADD)},
                code={p.name: digest(p) for p in (ROOT/"research").glob("*.py")},
                driver=digest(Path(__file__)))
    save(folder/"plan.json", plan)
    return plan


def rollout(folder, plan, case, name, adapter=None):
    route = folder/case["route"]
    require(digest(route) == case["sha256"] and digest(Path(__file__)) == plan["driver"], "Drift")
    r = evaluate(folder, route, case["seed"], name, LIMIT, adapter)
    require(r["status"] == "ok" or timeout_only(r), r.get("error", "Simulation failure"))
    require(r["inputs"] == {**plan["inputs"], route.name: case["sha256"]} and
            r["code"] == plan["code"], "Changed inputs")
    if adapter and r["status"] == "ok":
        verify_intervals(folder/r["folder"], r)
    return r


def train_seed(folder, plan, seed):
    start = time.monotonic()
    stop = start + BUDGET
    plan_hash = digest(folder/"plan.json")
    warm = Pair(seed)
    arms = {0: warm}
    for i, case in enumerate(plan["cases"][:30]):
        if i == 15:
            require(min(warm.count.values()) >= 2048, "Short warm-up")
            prefix = warm.checkpoint(folder, 15, plan_hash)
            arms = {k: Pair.restore(prefix, plan_hash)[0] for k in PERIODS}
        for period in list(arms)[::(-1 if (i+SEEDS.index(seed)) % 2 else 1)]:
            if time.monotonic() >= stop-12:
                raise TimeoutError("Training budget reached before rollout")
            pair = arms[period]
            trial = Trial(folder/case["route"], pair, "train", i, period)
            r = rollout(folder, plan, case, trial.policy_name, trial)
            stage = dict(seed=seed, period=period, episode=i+1, folder=r["folder"], agents={})
            if period:
                for j, a in pair.agents.items():
                    stage["agents"][j] = optimize(a, period, STEPS, stop)
                if i in (19, 24, 29):
                    dest = folder/str(period)
                    dest.mkdir(exist_ok=True)
                    pair.checkpoint(dest, i+1, plan_hash)
            stage["elapsed"] = round(time.monotonic()-start, 3)
            save(folder/r["folder"]/"learning.json", stage)
        if i in (14, 19, 24, 29):
            print("seed", seed, "episode", i+1, "seconds", stage["elapsed"], flush=True)
    return time.monotonic()-start


def validate(folder, plan, label):
    if isinstance(label, tuple):
        period, seed = label
        pair, episode = Pair.restore(folder/str(period)/f"seed-{seed}-ep-30.pt", digest(folder/"plan.json"))
        require(episode == 30 and pair.seed == seed, "Wrong checkpoint")
        for a in pair.agents.values():
            a.online.requires_grad_(False)
    failures = []
    for c in plan["cases"][30:]:
        trial = (Trial(folder/c["route"], pair, "validation", c["index"], period)
                 if isinstance(label, tuple) else None)
        r = rollout(folder, plan, c, trial.policy_name if trial else label, trial)
        if r["status"] != "ok":
            failures.append(r["folder"])
    return failures


def main():
    configure()
    start = time.monotonic()
    folder = Path(tempfile.mkdtemp(dir=ROOT/"runs", prefix="phase6-"))
    print(folder, flush=True)
    check(folder)
    plan = freeze(folder)
    with ProcessPoolExecutor(max_workers=5, initializer=configure) as pool:
        jobs = [pool.submit(train_seed, folder, plan, seed) for seed in SEEDS]
        costs = dict(zip(SEEDS, [job.result() for job in jobs]))
        save(folder/"training.json", costs)
        print("Training finished", costs, flush=True)
        labels = [*BASELINES, *((k, s) for s in SEEDS for k in PERIODS)]
        jobs = [pool.submit(validate, folder, plan, label) for label in labels]
        failures = [item for job in jobs for item in job.result()]
    summary = dict(plan_hash=digest(folder/"plan.json"), elapsed_s=time.monotonic()-start,
                   worker_seconds=costs, validation_failures=failures)
    save(folder/"complete.json", summary)
    print(summary)


if __name__ == "__main__":
    main()
