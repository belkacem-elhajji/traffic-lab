"""Export just the validated CPU policy tensors and their observation contract."""
import csv
import json
from pathlib import Path
import sys
import zipfile

import torch

from research.baseline import ROOT, INPUT, NET, digest
from research.signals import LIGHTS, validate_network
from research.train import Pair, SEEDS, weights


def export(folder, analysis):
    groups = validate_network(INPUT / NET)
    with (analysis/"agents.csv").open(newline="") as fp:
        expected = {(int(r["seed"]), r["light"]): r["final"] for r in csv.DictReader(fp)}
    plan_hash = digest(folder/"plan.json")
    plan = json.loads((folder/"plan.json").read_text())
    if digest(INPUT/NET) != plan["inputs"][NET]:
        raise ValueError("Network mismatch")
    meta = dict(plan_sha256=plan_hash, inputs=plan["inputs"], torch=str(torch.__version__),
                architecture="Linear(15,128), ReLU, Linear(128,128), ReLU, Linear(128,2)",
                actions=["hold", "switch"], lights={}, models={})
    for j in LIGHTS:
        meta["lights"][j] = [
            dict(lane=k, exits=groups[j, phase][k])
            for phase in (0, 2) for k in sorted(groups[j, phase])]
    output = analysis/"policies"
    output.mkdir()
    for seed in SEEDS:
        path = folder / f"seed-{seed}-ep-30.pt"
        pair, episode = Pair.restore(path, plan_hash)
        if episode != 30 or pair.seed != seed:
            raise ValueError("Unexpected checkpoint")
        filename = output / f"seed-{seed}.pt"
        torch.save({j: a.online.state_dict() for j, a in pair.agents.items()}, filename)
        test = Pair(0)
        data = torch.load(filename, map_location="cpu", weights_only=True)
        for j in LIGHTS:
            test.agents[j].online.load_state_dict(data[j], strict=True)
            if weights(test.agents[j]) != expected[seed, j]:
                raise ValueError("Validation weight mismatch")
        meta["models"][filename.name] = digest(filename)
    (output/"metadata.json").write_text(json.dumps(meta, indent=2), encoding="utf-8")
    (output/"README.md").write_text("""# Traffic RL v2 · Pilot policies

Simulation only. Each file contains two trained online state dictionaries, J1 and J2, at episode 30.
The matching network hash, lane order, architecture and policy file checksums are in metadata.json.
Load a trusted local file with torch.load(path, map_location="cpu", weights_only=True).
Load each dictionary into the corresponding Agent.online with strict=True and use eval mode,
torch.no_grad() and epsilon zero. Use research.ddqn.encode and the research.signals controller.

For each listed lane use halted count / 40, vehicle count / 40, mean halted count across exits / 40.
Append indicators for phase 0 and phase 2 and (age-30)/30. Only choose at green ages 30 through 59.
Preserve the 30 to 60 second green limits and mandatory 3 second yellows. Action 0 holds and 1 switches.
These files omit replay, optimizer, RNG and target states. Full local checkpoints are required to resume.
This is a short feasibility pilot with validation data only. No final test or deployment approval.
""", encoding="utf-8")
    with zipfile.ZipFile(analysis/"policies.zip", "x", zipfile.ZIP_DEFLATED) as z:
        for path in sorted(output.iterdir()):
            z.write(path, path.name)
    print("Verified", len(expected), "policies")


if __name__ == "__main__":
    export(Path(sys.argv[1]), Path(sys.argv[2]))
