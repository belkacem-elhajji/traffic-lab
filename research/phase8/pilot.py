"""Matched elapsed-time Double DQN. Reuse untouched Phase 6 random prefixes."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import shutil
import tempfile
import time

from research.baseline import ROOT, digest
from research.ddqn import GAMMA, Transition
from research.evaluate import save
from research.gate import check
from research.phase6.pilot import (BUDGET, PERIODS, SEEDS, STEPS, Trial, configure,
                                   optimize, require, rollout, validate)
from research.phase7.branches import SOURCE
from research.reporting.phase5 import read
from research.train import Pair, weights

WINDOW = 120


def windows(raw, seconds=WINDOW):
    """Stop at a free decision, true terminal or censored tail. Never cross reset."""
    require(seconds > 0, "Invalid horizon")
    for start, first in enumerate(raw):
        elapsed, reward = 0, 0.
        for i in range(start, len(raw)):
            step = raw[i]
            require(step.seconds > 0, "Invalid duration")
            if i > start:
                require(raw[i-1].successor == step.state, "Broken sequence")
            reward += GAMMA ** elapsed * step.reward
            elapsed += step.seconds
            if elapsed >= seconds or step.successor is None:
                yield Transition(first.state, first.action, reward, elapsed, step.successor)
                break


def transformed(pair):
    for j, a in pair.agents.items():
        raw = list(a.replay)
        require(len(raw) == pair.count[j] and a.updates == 0 and a.optimizer is None
                and weights(a) == pair.initial[j], "Prefix is not fresh")
        require(sum(x.successor is None for x in raw) == 15, "Incomplete warm-up")
        a.replay.clear()
        a.replay.extend(windows(raw))
        require(len(a.replay) == len(raw) >= 2048, "Missing warm-up windows")
    return pair


class MultiStep(Trial):
    def remember(self, j, step):
        # Keep each original one-decision interval for the independent SUMO audit.
        self.samples[j].append(step)
        self.pair.count[j] += 1

    def choose(self, j, state, request):
        before = self.random_count[j]
        action = super().choose(j, state, request)
        self.explored[j].append(self.random_count[j] > before)
        return action

    def init_agents(self):
        super().init_agents()
        self.explored = {j: [] for j in self.agents}

    def finish(self):
        info = super().finish()
        for j, agent in self.agents.items():
            raw = self.samples[j]
            items = list(windows(raw))
            require(not self.complete or len(items) == len(raw), "Dropped terminal")
            mixed = 0
            for i, sample in enumerate(items):
                n, k = raw[i].seconds, i+1
                while n < sample.seconds:
                    n += raw[k].seconds
                    k += 1
                mixed += any(self.explored[j][i+1:k])
            agent.replay.extend(items)
            info[j].update(windows=len(items), omitted=len(raw)-len(items),
                           short_terminal=sum(s.seconds < WINDOW for s in items),
                           elapsed=sum(s.seconds for s in items), intermediate_random=mixed,
                           replay_size=len(agent.replay))
            save(self.out/(j+"-windows.json"), [vars(s) for s in items])
        return info


def freeze(folder):
    source_hash = digest(SOURCE/"plan.json")
    require(source_hash == read(SOURCE/"complete.json")["plan_hash"], "Plan changed")
    plan = read(SOURCE/"plan.json")
    require(plan["periods"] == list(PERIODS) and plan["seeds"] == list(SEEDS)
            and plan["updates_per_episode"] == STEPS and plan["warmup"] == 15
            and plan["gamma"] == GAMMA and plan["budget_per_seed_s"] == BUDGET, "Prior protocol")
    require([c["demand"] for c in plan["cases"]] == [*range(1000,1030), *range(2000,2012)], "Split")
    for case in plan["cases"]:
        src = SOURCE/case["route"]
        require(digest(src) == case["sha256"], "Original demand changed")
        shutil.copyfile(src, folder/src.name)
    plan.update(source_hash=source_hash, multi_code=digest(Path(__file__)), minimum_s=WINDOW,
                intermediate="observed epsilon-greedy actions, uncorrected",
                warm_hash={str(s):digest(SOURCE/f"seed-{s}-ep-15.pt") for s in SEEDS})
    save(folder/"plan.json", plan)
    return plan


def train(folder, plan, seed):
    start = time.monotonic()
    stop = start + BUDGET
    prefix = SOURCE/f"seed-{seed}-ep-15.pt"
    require(digest(prefix) == plan["warm_hash"][str(seed)], "Prefix changed")
    checksum = digest(folder/"plan.json")
    arms = {}
    for period in PERIODS:
        pair, ep = Pair.restore(prefix, plan["source_hash"])
        require(pair.seed == seed and ep == 15, "Warm-up label")
        arms[period] = transformed(pair)
    for i, case in enumerate(plan["cases"][15:30], 15):
        for period in list(arms)[::(-1 if (i+SEEDS.index(seed)) % 2 else 1)]:
            if time.monotonic() >= stop-12:
                raise TimeoutError("Budget")
            require(digest(Path(__file__)) == plan["multi_code"], "Driver drift")
            pair = arms[period]
            trial = MultiStep(folder/case["route"], pair, "train", i, period)
            r = rollout(folder, plan, case, trial.policy_name, trial)
            if i == 15:
                original = next(p.parent for p in SOURCE.glob(f"train-{period}-{seed}-*/manifest.json")
                                if read(p)["seed"] == case["seed"])
                for name in ("signals.csv", "queues.csv"):
                    require(digest(original/name) == digest(folder/r["folder"]/name), "Prefix mismatch")
            ledger = {j: optimize(a, period, STEPS, stop) for j,a in pair.agents.items()}
            if i in (19,24,29):
                dest = folder/str(period)
                dest.mkdir(exist_ok=True)
                pair.checkpoint(dest, i+1, checksum)
            save(folder/r["folder"]/"learning.json",
                 dict(episode=i+1, period=period, seed=seed, agents=ledger, elapsed=time.monotonic()-start))
        if i in (19,24,29):
            print(seed, i+1, round(time.monotonic()-start,1), flush=True)
    return time.monotonic()-start


def main():
    configure()
    start = time.monotonic()
    folder = Path(tempfile.mkdtemp(dir=ROOT/"runs", prefix="phase8-"))
    print(folder, flush=True)
    check(folder)
    plan = freeze(folder)
    with ProcessPoolExecutor(5, initializer=configure) as pool:
        jobs = [pool.submit(train, folder, plan, seed) for seed in SEEDS]
        costs = dict(zip(SEEDS, [job.result() for job in jobs]))
        save(folder/"training.json", costs)
        print("Training finished", costs, flush=True)
        jobs = [pool.submit(validate, folder, plan, (k,s)) for s in SEEDS for k in PERIODS]
        failures = [item for job in jobs for item in job.result()]
    summary = dict(plan_hash=digest(folder/"plan.json"), elapsed_s=time.monotonic()-start,
                   worker_seconds=costs, validation_failures=failures)
    save(folder/"complete.json", summary)
    print(summary)


if __name__ == "__main__":
    main()
