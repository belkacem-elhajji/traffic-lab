"""Evaluate initiation and final policies on the same recorded validation inputs."""
from pathlib import Path
import tempfile,sys
from statistics import mean
import torch
from research.phase48.audit import p,ROOT,OLD,read,digest,require,save,SEEDS,export,a
from research.phase40.audit import response
from research.baseline import INPUT,NET
from research.signals import validate_network
from research.demand import REGIMES


def project(x):
    return [x[i*a.WIDTH+k] for i in range(4) for k in range(4)]+x[4*a.WIDTH:-2]


def swap(e,groups):
    # Shift stopped load only between external approaches. Keep movement and entry demand fixed.
    j,h,x = e["light"],e["phase"],e["state"]
    green,red = [[(start+i)*a.WIDTH for i,l in enumerate(sorted(groups[j,k]))
                  if l not in ("-E1_0","E1_0")] for start,k in ((0,h),(2,2-h))]
    for g in green:
        for r in red:
            if abs(x[g]-x[r])<.125 or max(x[g],x[r])+max(x[g+1],x[r+1])>1:
                continue
            y = x.copy()
            for k in (0,2,11):
                y[g+k],y[r+k] = x[r+k],x[g+k]
            y[4*a.WIDTH] += 2*(y[g]-x[g])
            return (x,y) if x[g]>x[r] else (y,x)


def eta(x):
    # Move one observed green-lane arrival between the nearest and furthest bins.
    for offset in (4,4+a.WIDTH):
        for i in range(offset,offset+4):
            if x[i]>=.1:
                near,far = x.copy(),x.copy()
                near[i] -= .1
                far[i] -= .1
                near[offset] += .1
                far[offset+3] += .1
                return near,far


@torch.no_grad()
def probe(model,arm,pairs):
    if not pairs:
        return dict(n=0,longer=0,shorter=0,mean_s=None)
    if arm=="B":
        pairs = [(project(x),project(y)) for x,y in pairs]
    idx = model.online(torch.tensor(pairs)).argmax(-1).tolist()
    d = [5*(u-v) for u,v in idx]
    return dict(n=len(d),longer=sum(k>0 for k in d),shorter=sum(k<0 for k in d),mean_s=mean(d))


@torch.no_grad()
def main(src):
    p.configure()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="probe48-"))
    print(dest,flush=True)
    layout = validate_network(INPUT/NET)
    rows,probes = [],[]
    for s in SEEDS:
        f = f"new{s}-done.json"
        obj = read(src/f)
        models = {str(n):p.restore(src/f"seed{s}-{n}.pt",obj["snapshots"][str(n)],src/"plan.json",s,n)
                  for n in (0,10,20,30)}
        models["B"] = p.reference(OLD/"B",s,30,read(OLD/"B"/f"{s}-done.json")["snapshots"])
        for regime in REGIMES:
            events = []
            for r in obj["rows"]:
                if r["split"]=="validation" and r["regime"]==regime:
                    file = src/r["folder"]/"decisions.json"
                    require(digest(file)==r["hashes"][file.name],"Inputs")
                    events.extend(read(file))
            thin = [dict(e,state=project(e["state"])) for e in events]
            pairs = [pair for e in events if (pair:=swap(e,layout))]
            arrivals = [pair for e in events if (pair:=eta(e["state"]))]
            for arm,model in models.items():
                states = thin if arm=="B" else events
                idx = model.online(torch.tensor([e["state"] for e in states])).argmax(-1).tolist()
                if arm=="30":
                    require(idx==[e["index"] for e in events],"Final predictions")
                rows.append(dict(seed=s,regime=regime,model=arm,**response(thin,idx)))
                for label,test in (("queue",pairs),("arrival",arrivals)):
                    probes.append(dict(seed=s,regime=regime,model=arm,probe=label,**probe(model,arm,test)))
    export(dest/"response.csv",rows)
    export(dest/"probes.csv",probes)
    save(dest/"probe.json",dict(code=digest(Path(__file__)),hashes={f"d{s}":digest(src/f"new{s}-done.json") for s in SEEDS}))


if __name__=="__main__":
    main(Path(sys.argv[1]))
