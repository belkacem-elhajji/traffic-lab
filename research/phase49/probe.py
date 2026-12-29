"""Frozen policies on common observations from each final hybrid trajectory."""
import sys
import tempfile
from pathlib import Path
import torch
from research.phase49.audit import ROOT,OLD,read,save,digest,require,export,SEEDS,p,a,validate_network,INPUT,NET
from research.phase40.probe import contrast
from research.phase40.audit import response
from research.demand import REGIMES


@torch.no_grad()
def main(src):
    p.configure()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="probe49-"))
    print(dest,flush=True)
    layout = validate_network(INPUT/NET)
    rows,probes = [],[]
    for s in SEEDS:
        obj = read(src/f"hybrid{s}-done.json")
        models = {str(n):p.restore(src/f"seed{s}-{n}.pt",obj["snapshots"][str(n)],src/"plan.json",s,n)
                  for n in (0,10,20,30)}
        models["B"] = p.reference(OLD/"B",s,30,read(OLD/"B"/f"{s}-done.json")["snapshots"])
        models["graded"] = a.graded()
        for regime in REGIMES:
            events = []
            for r in obj["rows"]:
                if r["split"]=="validation" and r["regime"]==regime:
                    file = src/r["folder"]/"decisions.json"
                    require(digest(file)==r["hashes"][file.name],"Inputs")
                    events.extend(read(file))
            states = torch.tensor([e["state"] for e in events])
            prior = a.preferred(states)
            initial = models["0"].online(states).argmax(-1)
            pairs = [pair for e in events if (pair:=contrast(e,layout))]
            for arm,model in models.items():
                idx = model.online(states).argmax(-1)
                if arm=="30":
                    require(idx.tolist()==[e["index"] for e in events],"Final predictions")
                if arm=="graded":
                    require(torch.equal(idx,prior),"Prior")
                rows.append(dict(seed=s,regime=regime,model=arm,changed_initial=int((idx!=initial).sum()),
                    shorter=int((idx<prior).sum()),longer=int((idx>prior).sum()),
                    **response(events,idx.tolist())))
                delta = []
                if pairs:
                    pred = model.online(torch.tensor(pairs)).argmax(-1).tolist()
                    delta = [5*(u-v) for u,v in pred]
                probes.append(dict(seed=s,regime=regime,model=arm,n=len(delta),
                    longer=sum(d>0 for d in delta),shorter=sum(d<0 for d in delta),
                    extra_seconds=sum(delta)))
    export(dest/"response.csv",rows)
    export(dest/"probes.csv",probes)
    save(dest/"probe.json",dict(code=digest(Path(__file__)),
        hashes={f"hybrid{s}-done.json":digest(src/f"hybrid{s}-done.json") for s in SEEDS}))


if __name__=="__main__":
    main(Path(sys.argv[1]))
