"""Greedy trace-cut Double DQN. Reuse untouched Phase 6 random prefixes."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import shutil
import tempfile
import time

from research.baseline import ROOT, digest
from research.ddqn import GAMMA
from research.evaluate import save
from research.gate import check
from research.phase6.pilot import (BUDGET, PERIODS, SEEDS, STEPS, Trial, configure,
                                   optimize, require, rollout, validate)
from research.phase7.branches import SOURCE
from research.reporting.phase5 import read
from research.train import Pair, weights

WINDOW = 120


from research.phase8.pilot import MultiStep, transformed, freeze as original
from research.phase9.sensitivity import SRC, evidence
from research.phase10.correction import Trace


def freeze(folder):
    old = read(SRC/"plan.json")
    evidence(old)
    for key, meta in read(ROOT/"legacy/manifest.json").items():
        require(digest(Path.home()/key)==meta["sha256"], "Legacy hash")
    plan = original(folder)
    require(read(folder/"plan.json")==old, "Not Phase 8 protocol")
    plan.update(correction=digest(Path(__file__).with_name("correction.py")),
                pilot10=digest(Path(__file__)), control=digest(SRC/"plan.json"),
                intermediate="cut before first online non-greedy action at replay")
    save(folder/"plan.json",plan)
    return plan


def prepare(pair):
    warm = {j:list(a.replay) for j,a in pair.agents.items()}
    transformed(pair)
    for j,a in pair.agents.items():
        a.trace = Trace(a)
        a.trace.append(warm[j],list(a.replay),True)
        a.loss = a.trace.loss
    return pair


class Corrected(MultiStep):
    def finish(self):
        info = super().finish()
        for j,a in self.agents.items():
            items = list(a.replay)[len(a.trace.index):]
            a.trace.append(self.samples[j],items)
        return info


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
        arms[period] = prepare(pair)
    for i, case in enumerate(plan["cases"][15:30], 15):
        for period in list(arms)[::(-1 if (i+SEEDS.index(seed)) % 2 else 1)]:
            if time.monotonic() >= stop-12:
                raise TimeoutError("Budget")
            require(digest(Path(__file__)) == plan["pilot10"] and digest(Path(__file__).with_name("correction.py")) == plan["correction"], "Driver drift")
            pair = arms[period]
            trial = Corrected(folder/case["route"], pair, "train", i, period)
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
                 dict(episode=i+1, period=period, seed=seed, agents=ledger,
                      horizons={j:a.trace.flush() for j,a in pair.agents.items()}, elapsed=time.monotonic()-start))
        if i in (19,24,29):
            print(seed, i+1, round(time.monotonic()-start,1), flush=True)
    return time.monotonic()-start


def main():
    configure()
    start = time.monotonic()
    folder = Path(tempfile.mkdtemp(dir=ROOT/"runs", prefix="phase10-"))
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
