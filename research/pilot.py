"""Run a predeclared matched baseline pilot. Never train or touch test demand."""
import argparse
from concurrent.futures import ProcessPoolExecutor
import json
from pathlib import Path
import tempfile
import time

from research.baseline import ROOT, INPUT, NET, ADD, LIMIT, digest
from research.demand import plan, generate, SPLITS
from research.evaluate import evaluate, save
from research.gate import check, matched

POLICIES = ("native", "actuated", "pressure")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--workers", type=int, default=3, choices=range(1, 5))
    parser.add_argument("--gate-only", action="store_true")
    parser.add_argument("--extended", action="store_true", help="Separate sensitivity run with a 6000 s cap")
    args = parser.parse_args()
    limit = 6000 if args.extended else LIMIT
    start = time.monotonic()
    (ROOT / "runs").mkdir(exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="pilot-", dir=ROOT / "runs"))
    print(folder, flush=True)
    gate = check(folder)
    if args.gate_only:
        return
    cases = []
    for regime, seed, sim_seed in plan():
        route, checksum = generate(folder, regime, seed)
        cases.append(dict(regime=regime, demand_seed=seed, seed=sim_seed, route=route.name,
                          sha256=checksum))
    save(folder / "plan.json", dict(splits=SPLITS, cases=cases, policies=POLICIES, limit_s=limit))
    paired = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        futures = []
        for i, case in enumerate(cases):
            order = POLICIES[i % 3:] + POLICIES[:i % 3]
            futures.append([pool.submit(evaluate, folder, folder / case["route"], case["seed"], name, limit)
                            for name in order])
        for case, jobs in zip(cases, futures):
            rows = [job.result() for job in jobs]
            case["runs"] = rows
            try:
                matched(rows, POLICIES)
                hashes = {NET: digest(INPUT / NET), ADD: digest(INPUT / ADD), case["route"]: case["sha256"]}
                if rows[0]["inputs"] != hashes or rows[0]["seed"] != case["seed"]:
                    raise ValueError("Frozen plan mismatch")
                case["status"] = "paired"
            except ValueError as exc:
                case.update(status="excluded", reason=str(exc))
            paired.append(case)
    results = dict(gate=gate, limit_s=limit, workers=args.workers, elapsed_s=round(time.monotonic()-start, 2), cases=paired)
    save(folder / "pilot.json", results)
    print("Paired", sum(c["status"] == "paired" for c in paired), "/", len(cases), flush=True)
    if any(c["status"] != "paired" for c in paired):
        raise SystemExit("Failed blocks retained in pilot.json. No complete-suite ranking allowed.")


if __name__ == "__main__":
    main()
