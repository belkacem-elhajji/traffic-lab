"""Secondary archived Phase 8 benchmark at the same update count."""
from pathlib import Path
import tempfile
import torch

from research.baseline import digest
from research.phase9.sensitivity import margins,SRC
from research.phase9.report import paired
from research.phase13.replay import checkpoint,model,RUN,SEEDS
from research.phase15.report import bank,record
from research.reporting.phase5 import require,read,export


@torch.inference_mode()
def main():
    torch.set_num_threads(1)
    dest=Path(tempfile.mkdtemp(dir=RUN,prefix="context15-"))
    print(dest,flush=True)
    data=bank()
    checks=read(RUN/"phase13-9fbngrpt/audit.json")["models"]
    require(digest(SRC/"plan.json")==read(SRC/"complete.json")["plan_hash"],"Phase 8")
    stats,details=[],[]
    for seed in SEEDS:
        file=SRC/"250"/f"seed-{seed}-ep-20.pt"
        require(checks[str(file.relative_to(RUN))]==digest(file),"Archived hash")
        snap=checkpoint(8,250,seed,20,checks)
        for j,g in data.items():
            require(snap[j]["updates"]==750,"Budget")
            a=model(snap[j])
            low,high=([r[i] for r in g] for i in (4,5))
            record(g,margins(a,low),margins(a,high),dict(arm="archived8",seed=seed,
                   light=j,update=750),stats,details)
    export(dest/"archived_networks.csv",stats)
    export(dest/"archived_probes.csv",list(paired(details,["probe"])))


if __name__=="__main__":
    main()
