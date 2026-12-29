"""Update 750 only. No simulator, fitting, optimizer or final demand."""
from pathlib import Path
import tempfile
import time
import torch

from research.baseline import digest
from research.ddqn import Agent
from research.evaluate import save
from research.phase6.pilot import configure
from research.phase9.report import read_rows
from research.phase9.sensitivity import decode
from research.phase13.replay import RUN, SEEDS
from research.phase19.core import predict, comparison
from research.reporting.phase5 import export,read,require
from research.train import weights

SRC = RUN/"phase18-fjk1htiz"
REF = RUN/"analysis18-11q8h5ho"
TRAIN = {"15":RUN/"phase15-ndty5jdt","17":RUN/"phase17-5iba1vb7"}


def models():
    bank = {}
    for version,src in TRAIN.items():
        require(digest(src/"plan.json")==read(src/"complete.json")["plan"],"Training")
        for r in read_rows(src/"snapshots.csv"):
            if r["update"]!=750:
                continue
            arm,s,j = r["arm"],int(r["seed"]),r["light"]
            file = src/arm/f"{s}-{j}-750.pt"
            require(digest(file)==r["sha"],"Snapshot")
            snap = torch.load(file,map_location="cpu",weights_only=True)
            require(all(snap[k]==r[k] for k in ("arm","seed","light","update")),"Labels")
            a = Agent(0)
            for net,key in ((a.online,"online"),(a.target,"target")):
                net.load_state_dict(snap[key],strict=True)
                net.eval().requires_grad_(False)
            require(weights(a)==r["weights"] and all(torch.equal(x,y) for x,y in
                    zip(a.online.parameters(),a.target.parameters(),strict=True)),"Target copy")
            bank[version+arm,s,j] = a
    require(len(bank)==50,"Models")
    for seed in SEEDS:
        for j in ("J1","J2"):
            require(weights(bank["15A",seed,j])==weights(bank["17uniform",seed,j]),"Duplicate")
    return bank


@torch.inference_mode()
def main():
    start = time.monotonic()
    configure()
    dest = Path(tempfile.mkdtemp(dir=RUN,prefix="phase19-"))
    print(dest,flush=True)
    done = read(SRC/"complete.json")
    require(done==read(REF/"audit.json")["source"] and digest(SRC/"results.json")==done["results"]
            and digest(SRC/"design.json")==done["design"],"Lineage")
    refs = {(r["trace"],r["light"],r["phase"],r["folder"]):r for r in read_rows(REF/"returns.csv")}
    bank = models()
    branches,pairs,failed = [],[],[]
    hashes = {}
    for block in read(SRC/"results.json"):
        for x in block["pairs"]:
            j = x["light"]
            decode(j,x["state"])
            raw,ref,man = [],[],[]
            for act,key in enumerate(("hold","switch")):
                path = SRC/x[key]
                r = read(path/"manifest.json")
                file = path/(j+"-intervals.json")
                hashes[str(file.relative_to(SRC))] = digest(file)
                seq = read(file)[x["idx"]:]
                require(seq[0]["state"]==x["state"] and seq[0]["action"]==act and
                        r["seed"]==10000+x["trace"] and
                        r["adapter"]["anchors"][f'{j}-{x["phase"]}']["snapshot"]==x["snapshot"],"Branch")
                require((seq[-1]["successor"] is None)==(not r["unfinished"]),"Reset")
                raw.append(seq)
                man.append(r)
                ref.append(refs.get((x["trace"],j,x["phase"],path.name)))
            delay = None if any(r["unfinished"] for r in man) else man[1]["mean_delay_s"]-man[0]["mean_delay_s"]
            meta = {k:x[k] for k in ("trace","regime","light","phase","t","pressure","stopped")}
            for (arm,seed,light),a in bank.items():
                if j!=light:
                    continue
                for mode in (["120",arm[-1]] if arm in ("15C","15D") else ["120"]):
                    label = dict(**meta,arm=arm,seed=seed,mode=mode)
                    both = []
                    for i,seq in enumerate(raw):
                        b = predict(a,seq,mode,not man[i]["unfinished"])
                        if delay is not None:
                            require(abs(b["actual"]-ref[i]["queue_0.995_full"])<1e-6,"Return")
                        branches.append(dict(**label,action=i,unfinished=man[i]["unfinished"],**b))
                        both.append(b)
                    d = comparison(*both,delay)
                    if delay is None:
                        failed.append(dict(**label,hold_unfinished=man[0]["unfinished"],
                                           switch_unfinished=man[1]["unfinished"],**d))
                    else:
                        pairs.append(dict(**label,delay=delay,exact120=ref[1]["queue_0.995_120"]-
                                          ref[0]["queue_0.995_120"],**d))
    require((len(pairs),len(failed))==(76*35,4*35),"Panel")
    for name,data in (("branches",branches),("pairs",pairs),("failed",failed)):
        export(dest/(name+".csv"),data)
    save(dest/"audit.json",dict(seconds=time.monotonic()-start,source=done,inputs=hashes,
         checkpoints={k:digest(v/"snapshots.csv") for k,v in TRAIN.items()},
         code=digest(Path(__file__)),core=digest(Path(__file__).with_name("core.py")),
         reference=digest(REF/"returns.csv"),pairs=digest(dest/"pairs.csv")))


if __name__=="__main__":
    main()
