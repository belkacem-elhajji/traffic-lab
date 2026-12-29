"""CPU feasibility pilot. Each seed has independent weights, replay and optimizer."""
import argparse
import hashlib
import json
from pathlib import Path
import tempfile
import time

import torch

from research.baseline import ROOT, INPUT, NET, ADD, digest
from research.ddqn import Agent, Transition, GAMMA, BATCH, SYNC
from research.demand import generate, REGIMES
from research.evaluate import evaluate, save
from research.gate import check, matched
from research.preflight import Adapter
from research.signals import LIGHTS
from research.verify_replay import verify_intervals

SEEDS = (11, 23, 37, 53, 71)
BASELINES = ("native", "actuated", "pressure")
LIMIT = 6000


def epsilon(n):
    return max(.05, 1 - .95*n/20000)


def weights(agent):
    return hashlib.sha256(b"".join(p.detach().numpy().tobytes() for p in agent.online.parameters())).hexdigest()


class Pair:
    def __init__(self, seed):
        self.seed = seed
        self.agents = {j: Agent(seed+i) for i, j in enumerate(LIGHTS)}
        self.count = dict.fromkeys(LIGHTS, 0)
        self.initial = {j: weights(a) for j, a in self.agents.items()}

    def checkpoint(self, folder, episode, plan_hash):
        data = dict(seed=self.seed, episode=episode, count=self.count, plan_hash=plan_hash)
        for j, a in self.agents.items():
            data[j] = dict(online=a.online.state_dict(), target=a.target.state_dict(),
                           optimizer=a.optimizer.state_dict() if a.optimizer else None,
                           rng=a.rng.getstate(), updates=a.updates,
                           replay=[(s.state, s.action, s.reward, s.seconds, s.successor) for s in a.replay])
        path = folder / f"seed-{self.seed}-ep-{episode}.pt"
        with path.open("xb") as fp:
            torch.save(data, fp)
        return path

    @classmethod
    def restore(cls, path, plan_hash):
        data = torch.load(path, weights_only=True, map_location="cpu")
        if data["plan_hash"] != plan_hash:
            raise ValueError("Different plan")
        pair = cls(data["seed"])
        pair.count = data["count"]
        for j, a in pair.agents.items():
            row = data[j]
            a.online.load_state_dict(row["online"])
            a.target.load_state_dict(row["target"])
            a.rng.setstate(row["rng"])
            a.replay.extend(Transition(*s) for s in row["replay"])
            a.updates = row["updates"]
            if row["optimizer"]:
                a.optimizer = torch.optim.Adam(a.online.parameters(), lr=3e-4)
                a.optimizer.load_state_dict(row["optimizer"])
        return pair, data["episode"]


class Episode(Adapter):
    def __init__(self, route, pair, training):
        super().__init__(route, seed=pair.seed)
        self.pair, self.training = pair, training
        self.policy_name = ("train-" if training else "ddqn-") + str(pair.seed)

    def init_agents(self):
        self.agents = self.pair.agents
        self.samples = {j: [] for j in LIGHTS}
        self.losses = {j: [] for j in LIGHTS}
        self.before = {j: weights(a) for j, a in self.agents.items()}
        for a in self.agents.values():
            a.online.train(self.training)

    def remember(self, j, step):
        self.samples[j].append(step)
        if self.training:
            a = self.agents[j]
            a.replay.append(step)
            self.pair.count[j] += 1
            if len(a.replay) >= 2048 and self.pair.count[j] % 4 == 0:
                self.losses[j].append(a.update())

    def choose(self, j, state, request):
        return self.agents[j].choose(state, epsilon(self.pair.count[j]) if self.training else 0.)

    def finish(self):
        info = dict(seed=self.seed, training=self.training, gamma=GAMMA,
                    torch=str(torch.__version__), truncated=not self.complete)
        for j, a in self.agents.items():
            if self.complete and j in self.open:
                self.remember(j, self.open[j].close(None))
            after = weights(a)
            if not self.training and self.before[j] != after:
                raise RuntimeError("Validation changed network")
            save(self.out / (j+"-intervals.json"), [vars(s) for s in self.samples[j]])
            losses = self.losses[j]
            info[j] = dict(initial=self.pair.initial[j], before=self.before[j], after=after,
                           decisions=len(self.samples[j]), total=self.pair.count[j], updates=a.updates,
                           epsilon_end=epsilon(self.pair.count[j]) if self.training else 0.,
                           mean_loss=sum(losses)/len(losses) if losses else None,
                           censored=int(not self.complete and j in self.open))
        return info


def make_plan(folder):
    cases = []
    for split, first, n in (("train", 1000, 30), ("validation", 2000, 12)):
        for i in range(n):
            regime = REGIMES[i % 3]
            route, sha = generate(folder, regime, first+i, split)
            cases.append(dict(split=split, regime=regime, demand=first+i, seed=10000+first+i,
                              route=route.name, sha256=sha))
    plan = dict(cases=cases, seeds=SEEDS, baselines=BASELINES, limit=LIMIT, gamma=GAMMA,
                batch=BATCH, sync=SYNC, warmup=2048, update_every=4, epsilon_steps=20000,
                lr=.0003, budget_s=1800, torch=str(torch.__version__),
                inputs={k: digest(INPUT/k) for k in (NET, ADD)},
                code={p.name: digest(p) for p in (ROOT/"research").glob("*.py")})
    save(folder/"plan.json", plan)
    return plan


def timeout_only(r):
    return (r.get("end_s") == LIMIT and r.get("unfinished", 0) > 0
            and r.get("teleports") == r.get("collision_samples") == 0
            and r["arrived"] == r["finished"] == r["scheduled"] - r["unfinished"]
            and len(r["unserved_ids"]) == r["unfinished"]
            and "incomplete service" in r.get("error", ""))


def run(folder, source, plan, case, policy, deadline):
    if time.monotonic() >= deadline:
        raise TimeoutError("Pilot budget exhausted")
    route = source/case["route"]
    if digest(route) != case["sha256"]:
        raise ValueError("Demand changed")
    adapter = None
    if isinstance(policy, Pair):
        adapter = Episode(route, policy, case["split"] == "train")
        policy = adapter.policy_name
    r = evaluate(folder, route, case["seed"], policy, LIMIT, adapter)
    if r["status"] != "ok" and not timeout_only(r):
        raise RuntimeError(r["error"])
    if r["inputs"] != {**plan["inputs"], route.name: case["sha256"]} or r["code"] != plan["code"]:
        raise RuntimeError("Input or code drift")
    if adapter and r["status"] == "ok":
        verify_intervals(folder/r["folder"], r)
    return r


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--resume", type=Path, help="Local seed checkpoint in original pilot folder")
    args = parser.parse_args()
    torch.set_num_threads(1)
    torch.use_deterministic_algorithms(True)
    start = time.monotonic()
    folder = Path(tempfile.mkdtemp(dir=ROOT/"runs", prefix="phase5-"))
    print(folder, flush=True)
    check(folder)
    source = args.resume.resolve().parent if args.resume else folder
    if args.resume:
        if source.parent != (ROOT/"runs").resolve():
            raise ValueError("Expected project checkpoint")
        plan = json.loads((source/"plan.json").read_text())
        save(folder/"plan.json", plan)
    else:
        plan = make_plan(folder)
    plan_hash = digest(source/"plan.json")
    deadline = start + plan["budget_s"]
    cases = plan["cases"]
    failures = []
    pairs = []
    for seed in SEEDS:
        if args.resume:
            pair, offset = Pair.restore(args.resume, plan_hash)
        else:
            pair, offset = Pair(seed), 0
        for n, case in enumerate(cases[offset:30], offset+1):
            row = run(folder, source, plan, case, pair, deadline)
            if row["status"] != "ok":
                failures.append(row["folder"])
            if n == 3 or n % 10 == 0:
                print("progress", pair.seed, n, pair.count, round(time.monotonic()-start, 1), flush=True)
            if n % 10 == 0:
                checkpoint = pair.checkpoint(folder, n, plan_hash)
                pair, _ = Pair.restore(checkpoint, plan_hash)
        pairs.append(pair)
        if args.resume:
            break
    policies = [*BASELINES, *pairs]
    names = [*BASELINES, *(f"ddqn-{p.seed}" for p in pairs)]
    for i, case in enumerate(cases[30:]):
        order = policies[i % len(policies):] + policies[:i % len(policies)]
        rows = [run(folder, source, plan, case, p, deadline) for p in order]
        failures.extend(r["folder"] for r in rows if r["status"] != "ok")
        # Validate pairing even in a failed block, without changing run status.
        if any(r["status"] != "ok" for r in rows):
            for key in ("seed", "inputs", "config", "code", "arguments", "scheduled", "sumo", "python"):
                if any(r[key] != rows[0][key] for r in rows):
                    raise ValueError("Mismatched " + key)
        else:
            matched(rows, names)
    summary = dict(elapsed_s=round(time.monotonic()-start, 2), policies=names, plan_hash=plan_hash, failures=failures)
    save(folder/"complete.json", summary)
    print(summary)


if __name__ == "__main__":
    main()
