"""One legal intervention per frozen validation replay, no optimizer or test traffic."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import tempfile
import time

from research.baseline import ROOT, digest
from research.evaluate import evaluate, save
from research.gate import check
from research.phase6.pilot import Trial, configure
from research.reporting.phase5 import read, require
from research.train import LIMIT, Pair, timeout_only, weights
from research.verify_replay import verify_intervals

SOURCE = ROOT/"runs/phase6-w2kt_cl7"


def imbalance(s):
    diff = round(40*(s[6]+s[9]-s[0]-s[3]))
    return diff if s[12] else -diff


def eligible(t, state, action):
    return 375 <= t < 1300 and action == 0 and state[-1] < 29/30 and imbalance(state) >= 5


class Branch(Trial):
    def init_agents(self):
        super().init_agents()
        self.t, self.change = 0, None

    def choose(self, j, state, request):
        action = super().choose(j, state, request)
        if self.change is None and eligible(self.t, state, action):
            self.change = dict(t=self.t, j=j, idx=len(self.samples[j]), excess=imbalance(state))
            return 1
        return action

    def after_step(self, t, queues, r):
        super().after_step(t, queues, r)
        self.t = t+1

    def finish(self):
        return dict(super().finish(), intervention=self.change)


def prefix(path, count):
    with path.open("rb") as fp:
        return [next(fp) for _ in range(count+1)]


def paired(old, new, dest):
    for k in ("seed", "inputs", "config", "code", "arguments", "scheduled", "sumo", "python"):
        require(old[k] == new[k], "Unmatched "+k)
    before, after = SOURCE/old["folder"], dest/new["folder"]
    change = new["adapter"]["intervention"]
    if not change:
        require(digest(before/"signals.csv") == digest(after/"signals.csv"), "Unexpected drift")
        return
    for name, count in (("signals.csv", change["t"]*2), ("queues.csv", change["t"])):
        require(prefix(before/name, count) == prefix(after/name, count), "Prefix drift")
    file = change["j"]+"-intervals.json"
    h, s = [read(d/file)[change["idx"]] for d in (before, after)]
    require(h["state"] == s["state"] and (h["action"], s["action"]) == (0, 1)
            and (h["seconds"], s["seconds"]) == (1, 33), "Unmatched intervention")


def run_arm(dest, period, seed, index):
    checksum = digest(SOURCE/"plan.json")
    require(checksum == read(SOURCE/"complete.json")["plan_hash"], "Plan changed")
    pair, ep = Pair.restore(SOURCE/str(period)/f"seed-{seed}-ep-30.pt", checksum)
    require(ep == 30 and pair.seed == seed, "Wrong policy")
    for a in pair.agents.values():
        a.online.eval().requires_grad_(False)
    for case in read(SOURCE/"plan.json")["cases"]:
        if case["split"] != "validation":
            continue
        require(2000 <= case["demand"] <= 2011, "Reserved demand")
        key = (f"validation-{period}-{seed}", case["seed"])
        old = read(SOURCE/index[key]/"manifest.json")
        for j, a in pair.agents.items():
            require(weights(a) == old["adapter"][j]["before"], "Weights")
        route = SOURCE/case["route"]
        require(digest(route) == case["sha256"], "Demand")
        trial = Branch(route, pair, "validation", case["index"], period)
        trial.policy_name = f"branch-{period}-{seed}"
        r = evaluate(dest, route, case["seed"], trial.policy_name, LIMIT, trial)
        require(r["status"] == "ok" or timeout_only(r), r.get("error", "Simulation"))
        paired(old, r, dest)
        if r["status"] == "ok":
            verify_intervals(dest/r["folder"], r)
        save(dest/r["folder"]/"pair.json", dict(original=old["folder"], regime=case["regime"],
                                                 seed=seed, period=period, demand=case["demand"]))


def main():
    configure()
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs", prefix="phase7-"))
    print(dest, flush=True)
    index = {}
    for path in SOURCE.glob("validation-*/manifest.json"):
        r = read(path)
        index[r["policy"], r["seed"]] = r["folder"]
    require(len(index) == 120, "Missing validation")
    plan = read(SOURCE/"plan.json")
    save(dest/"design.json", dict(source=digest(SOURCE/"plan.json"), code=digest(Path(__file__)),
                                 rule="first greedy hold in [375,1300), age 30-58, red excess >=5, J1 first",
                                 horizons=[33, 120, 600], workers=5))
    check(dest)
    with ProcessPoolExecutor(5, initializer=configure) as pool:
        jobs = [pool.submit(run_arm, dest, k, s, index) for k in plan["periods"] for s in plan["seeds"]]
        for job in jobs:
            job.result()
    save(dest/"complete.json", dict(seconds=time.monotonic()-start, pairs=len(index)))


if __name__ == "__main__":
    main()
