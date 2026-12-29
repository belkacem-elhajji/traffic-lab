"""Paired age sensitivity probe on common frozen validation states. No training."""
from pathlib import Path
import sys
import zipfile

import torch

from research.baseline import digest
from research.reporting.phase5 import export, read, require
from research.signals import LIGHTS
from research.train import Pair, weights


@torch.inference_mode()
def probe(folder, dest):
    torch.set_num_threads(1)
    plan = read(folder/"plan.json")
    plan_hash = digest(folder/"plan.json")
    index = {}
    for path in folder.glob("validation-*/manifest.json"):
        r = read(path)
        index[r["policy"], r["seed"]] = (path.parent, r)
    rows = []
    with zipfile.ZipFile(dest/"policies.zip", "x", zipfile.ZIP_DEFLATED) as z:
        z.write(folder/"plan.json", "plan.json")
        z.writestr("README.md", """# Phase 6 simulation policies
Each file is named by target interval and base seed. Each contains the J1 and J2 online
state dictionaries at episode 30. Use trusted local files with weights_only=True on CPU.
Use research.ddqn.Agent.online.load_state_dict with strict=True and research.ddqn.encode.
Evaluate greedily at green ages 30 to 59 with the project signal controller. No deployment.
Full local checkpoints are needed to resume. These exports contain no optimizer or replay.
""")
        for seed in plan["seeds"]:
            arms = {}
            for period in plan["periods"]:
                p, n = Pair.restore(folder/str(period)/f"seed-{seed}-ep-30.pt", plan_hash)
                require(n == 30 and p.seed == seed, "Checkpoint label")
                arms[period] = p
                filename = dest/f"copy-{period}-seed-{seed}.pt"
                with filename.open("xb") as fp:
                    torch.save({j:a.online.state_dict() for j,a in p.agents.items()}, fp)
                restored = torch.load(filename, map_location="cpu", weights_only=True)
                for j, a in p.agents.items():
                    a.online.load_state_dict(restored[j], strict=True)
                z.write(filename, filename.name)
            for c in plan["cases"][30:]:
                for j in LIGHTS:
                    for origin in plan["periods"]:
                        path, r = index[f"validation-{origin}-{seed}", c["seed"]]
                        samples = read(path/f"{j}-intervals.json")
                        x = torch.tensor([s["state"] for s in samples], dtype=torch.float32)
                        action = torch.tensor([s["action"] for s in samples])
                        for period, p in arms.items():
                            agent = p.agents[j]
                            agent.online.eval()
                            if period == origin:
                                require(weights(agent) == r["adapter"][j]["before"], "Changed policy")
                                # Batched and one-row CPU matrix multiplication can round near ties differently.
                                for idx in (agent.online(x).argmax(1) != action).nonzero().flatten().tolist():
                                    require(agent.choose(samples[idx]["state"]) == samples[idx]["action"],
                                            "Greedy mismatch")
                            early, late = x.clone(), x.clone()
                            early[:, -1], late[:, -1] = 0., 29/30
                            h30 = agent.online(early).argmax(1) == 0
                            h59 = agent.online(late).argmax(1) == 0
                            rows.append(dict(seed=seed, demand=c["demand"], regime=c["regime"],
                                             light=j, source=origin, period=period, samples=len(x),
                                             hold30=int(h30.sum()), hold59=int(h59.sum()),
                                             flips=int((h30 != h59).sum())))
    export(dest/"age.csv", rows)
    print("Probe rows", len(rows))


if __name__ == "__main__":
    probe(Path(sys.argv[1]), Path(sys.argv[2]))
