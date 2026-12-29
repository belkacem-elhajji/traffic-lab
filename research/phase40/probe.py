"""Queue-swap sensitivity on recorded states. Diagnostic only."""
import sys
import tempfile
from pathlib import Path
from statistics import mean
import torch
from research.phase40.audit import checkpoint,ROOT,read,save,digest,require,configure,SEEDS,export,a
from research.signals import validate_network
from research.baseline import INPUT,NET


def contrast(e,groups):
    # Swap the current and previous queues, keeping moving traffic fixed.
    # Exclude the inbound connector, which the other signal also observes.
    j,h = e["light"],e["phase"]
    offsets = [[base+4*i for i,k in enumerate(sorted(groups[j,phase]))
                if k not in ("-E1_0","E1_0")] for base,phase in ((0,h),(8,2-h))]
    x = e["state"]
    for g in offsets[0]:
        for r in offsets[1]:
            if abs(x[g]-x[r])<.125:
                continue
            if max(x[g],x[r])+max(x[g+1],x[r+1])>1:
                continue
            y = x.copy()
            y[g],y[r] = x[r],x[g]
            y[g+2],y[r+2] = x[r+2],x[g+2]
            y[16] += 2*(y[g]-x[g])
            return (x,y) if x[g]>x[r] else (y,x)


def main(src):
    configure()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="probe40-"))
    print(dest,flush=True)
    layout = validate_network(INPUT/NET)
    done = read(src/"complete.json")
    rows = []
    for s in SEEDS:
        f = f"{s}-done.json"
        require(digest(src/f)==done["hashes"][f],"Seed")
        obj = read(src/f)
        models = {n:checkpoint(src,s,n,obj["snapshots"]) for n in (0,30)}
        for regime in ("light","directional","surge"):
            pairs = []
            for run in obj["rows"]:
                if run["split"]!="validation" or run["regime"]!=regime:
                    continue
                file = src/run["folder"]/"decisions.json"
                require(digest(file)==run["hashes"][file.name],"Decisions")
                for e in read(file):
                    pair = contrast(e,layout)
                    if pair:
                        pairs.append(pair)
            for n,m in models.items():
                with torch.no_grad():
                    v = m.online(torch.tensor(pairs)).argmax(-1)
                    delta = [a.ACTIONS[g]-a.ACTIONS[r] for g,r in v.tolist()]
                rows.append(dict(seed=s,episode=n,regime=regime,n=len(delta),
                    longer=sum(x>0 for x in delta),shorter=sum(x<0 for x in delta),
                    unchanged=delta.count(0),mean_extra_s=mean(delta)))
    export(dest/"swaps.csv",rows)
    save(dest/"probe.json",dict(code=digest(Path(__file__)),source=digest(src/"complete.json")))


if __name__=="__main__":
    main(Path(sys.argv[1]))
