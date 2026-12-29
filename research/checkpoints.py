"""Read-only checkpoint forensics. Shadow predictions never drive the signals."""
from collections import deque
import json
import math
from pathlib import Path
import shutil
import tempfile

import torch
from torch import nn

from research.baseline import ROOT, INPUT, ROUTES, digest
from research.evaluate import evaluate, save
from research.signals import LIGHTS


def load_copy(path, checksum):
    if digest(path) != checksum:
        raise ValueError("Checkpoint changed")
    state = torch.load(path, weights_only=True, map_location="cpu")
    layers = []
    for width in (13, 128, 128):
        layers.extend([nn.Linear(width, 128), nn.LayerNorm(128), nn.LeakyReLU(.01)])
    model = nn.Module()
    model.network = nn.Sequential(*layers, nn.Linear(128, 2))
    for k, expected in model.state_dict().items():
        value = state[k]
        if (value.shape != expected.shape or value.dtype != expected.dtype
                or not torch.isfinite(value).all()):
            raise ValueError(k)
    model.load_state_dict(state, strict=True)
    return model.network.eval().requires_grad_(False)


class Shadow:
    policy_name = 'native'

    def start(self, c, out, groups):
        self.c = c
        self.rows = {j: [] for j in LIGHTS}
        self.wait = {j: deque(maxlen=100) for j in LIGHTS}
        self.det = {}
        if tuple(c.trafficlight.getIDList()) != LIGHTS:
            raise ValueError("Agent mapping changed")
        for i, j in enumerate(LIGHTS):
            lanes = set(c.trafficlight.getControlledLanes(j))
            ids = [d for d in c.lanearea.getIDList() if c.lanearea.getLaneID(d) in lanes]
            if ids != [f"e2_{k}" for k in range(i*4, i*4+4)]:
                raise ValueError("Detector order changed")
            self.det[j] = {d: c.lanearea.getLength(d) for d in ids}
        self.out = out

    def act(self, j, clock, queues, counts, request):
        t = len(self.rows[j])
        if t >= 1500:
            return request
        area, veh = self.c.lanearea, self.c.vehicle
        seen = set()
        density = []
        for d, length in self.det[j].items():
            ids = area.getLastStepVehicleIDs(d)
            seen.update(ids)
            density.append(min(1., len(ids)/length))
        stops = speed = 0.
        for car in sorted(seen):
            v = veh.getSpeed(car)
            stops += v < .1
            speed += v / veh.getMaxSpeed(car)
            self.wait[j].append(veh.getWaitingTime(car))
        n = max(1, len(seen))
        hist = self.wait[j]
        features = [*density, clock.phase, stops/n, speed/n, t/1500, len(seen)/40,
                    math.log1p(sum(hist)/max(1, len(hist))), 0., 0., 0.]
        self.rows[j].append([clock.age, *features])
        return request

    def finish(self):
        save(self.out / "features.json", self.rows)
        return self.det


@torch.inference_mode()
def probe(net, rows):
    raw = torch.tensor(rows, dtype=torch.float32)
    x = raw[:, 1:].clamp(0, 10)/10
    q = net(x)
    if not torch.isfinite(q).all():
        raise ValueError("Invalid Q")
    switches = q.argmax(1).bool()
    green = (raw[:, 5] % 2 == 0)
    choice = green & (raw[:, 0] >= 30) & (raw[:, 0] < 60)
    cleared = x.clone()
    cleared[:, :4] = 0
    return dict(samples=len(x), switches=int(switches.sum()), choices=int(choice.sum()),
                switch_at_choice=int(switches[choice].sum()),
                yellow_requests=int(switches[~green].sum()),
                density_ablation_flips=int((net(cleared).argmax(1) != switches).sum()),
                mean_gap=float((q[:, 1]-q[:, 0]).mean()),
                empty_q=q[0].tolist()), q.tolist()


def main():
    torch.set_num_threads(1)
    manifest = json.loads((ROOT / "legacy/manifest.json").read_text())
    folder = Path(tempfile.mkdtemp(dir=ROOT / "runs", prefix="weights-"))
    print(folder, flush=True)
    nets = {}
    for key, meta in manifest.items():
        src = Path.home() / key
        if digest(src) != meta["sha256"]:
            raise ValueError("Original changed")
        if src.suffix == ".pth":
            dest = folder / (src.parent.name + "-" + src.name)
            shutil.copyfile(src, dest)
            nets[dest.stem] = (load_copy(dest, meta["sha256"]), meta["sha256"])
    if len(nets) != 9:
        raise ValueError("Unexpected inventory")
    shadow = Shadow()
    run = evaluate(folder, INPUT / ROUTES, 42, "native", adapter=shadow)
    if run["status"] != "ok":
        raise RuntimeError(run["error"])
    report = {}
    for name, (net, checksum) in nets.items():
        row = dict(sha256=checksum, parameters=sum(p.numel() for p in net.parameters()))
        if "agent_" in name:
            j = LIGHTS[int(name.split("agent_")[1][0])]
            stats, values = probe(net, shadow.rows[j])
            row.update(light=j, **stats)
            save(folder / (name + ".json"), values)
        else:
            row["zero_q"] = net(torch.zeros(1, 13))[0].tolist()
        report[name] = row
        print(name, row)
    save(folder / "audit.json", report)


if __name__ == "__main__":
    main()
