"""Audit matching and measure traffic responses at the same legal clock."""
from collections import defaultdict
from pathlib import Path
import tempfile
import sys
import torch

from research.baseline import digest
from research.ddqn import Agent
from research.evaluate import save
from research.phase9.report import read_rows,grouped,paired
from research.phase9.sensitivity import decode,describe,margins,GROUPS
from research.phase12.report import bootstrap
from research.phase14.report import summaries,horizons
from research.phase15.pilot import RUN,ARMS,MARKS,OLD
from research.reporting.phase5 import export,require,read
from research.signals import Request,policy
from research.train import weights


def bank():
    path=RUN/"phase9-4w2bgu5z/bank.json"
    require(digest(path)==read(RUN/"analysis10-k9rrc0q8/audit.json")["bank"],"Bank")
    data=defaultdict(list)
    for regime,j,phase,t,_,_,probe,x,y in read(path):
        require(x[12:]==y[12:] and 2000<=t<=2011,"Pair")
        data[j].append((regime,phase,t,probe,x,y))
    require(sum(len(x) for x in data.values())==11304,"Bank size")
    return data


def decisions(rows,left,right):
    """Variation on actual states inside the same phase and green age."""
    cells=defaultdict(set)
    actions=[]
    edits=0
    for (regime,phase,t,probe,x,y),a,b in zip(rows,left.tolist(),right.tolist(),strict=True):
        if probe=="real":
            cells[phase,round(x[-1]*30)].add(a>0)
            actions.append(a>0)
        else:
            edits+=int((a>0)!=(b>0))
    return dict(observed=len(actions),switches=sum(actions),vary=int(len(set(actions))>1),
                varying_clocks=sum(len(x)>1 for x in cells.values()),clocks=len(cells),
                changes=edits,sensitive=int(edits>0))


def record(rows,a,b,label,stats,details):
    stats.append(dict(**label,**decisions(rows,a,b)))
    idx=defaultdict(list)
    for i,(regime,_,t,probe,_,_) in enumerate(rows):
        idx[regime,t,probe].append(i)
    for (regime,t,probe),ids in idx.items():
        details.append(dict(**label,regime=regime,trace=t,probe=probe,
                            **describe(a[ids],b[ids],label["seed"]!=0)))


def control(j,state):
    clock,_,q,n=decode(j,state)
    return [1]+[int(policy(name,clock,j,GROUPS,q,n)==Request.SWITCH)
                for name in ("scripted","actuated","pressure")]


def audit(src):
    plan=read(src/"plan.json")
    require(digest(src/"plan.json")==read(src/"complete.json")["plan"],"Plan")
    for x in plan["inputs"]:
        name=f"draws-{x['seed']}-{x['light']}.pt"
        file=src/name
        require(digest(file)==x["full_draws"] and digest(OLD/name)==x["draws"],"Draws")
        draws=torch.load(file,map_location="cpu",weights_only=True)
        require(draws.shape==(750,128) and torch.equal(draws[:150],
                torch.load(OLD/name,map_location="cpu",weights_only=True)),"Prefix")
    loss=read_rows(src/"loss.csv")
    require(len(loss)==22500,"Loss history")
    for key,g in grouped(loss,["arm","seed","light"]):
        require(sorted(x["update"] for x in g)==list(range(1,751)),"Updates")
    lengths=read_rows(src/"lengths.csv")
    for key,g in grouped(lengths,["arm","seed","light"]):
        require(sum(x["n"] for x in g)==96000 and
                all(x["seconds"]>=120 or x["terminal"] for x in g),"Windows")
    snaps=read_rows(src/"snapshots.csv")
    require(len(snaps)==210,"Snapshots")
    return lengths,snaps


def timecourse(stats):
    for key,g in grouped(stats,["arm","update"]):
        yield dict(**key,networks=len(g),always_hold=sum(x["switches"]==0 for x in g),
                   always_switch=sum(x["switches"]==x["observed"] for x in g),
                   variable=sum(x["vary"] for x in g),
                   same_clock=sum(x["varying_clocks"]>0 for x in g),
                   sensitive=sum(x["sensitive"] for x in g),
                   changes=sum(x["changes"] for x in g),
                   edit_pct=100*sum(x["changes"] for x in g)/(6886*len(g)/2))


def contrasts(details):
    cells=defaultdict(lambda:[0,0])
    for x in details:
        if x["update"]==750 and x["probe"]!="real":
            c=cells[x["arm"],x["seed"],x["trace"]]
            c[0]+=x["flips"]
            c[1]+=x["n"]
    for left,right in (("C","A"),("C","D"),("D","A")):
        rows=[]
        for (arm,seed,t),(n,count) in list(cells.items()):
            if arm==left:
                m,total=cells[right,seed,t]
                require(total==count and count>0,"Trace matching")
                rows.append(dict(seed=seed,trace=t,flip_pp=100*(n-m)/count))
        require(len(rows)==60,"Paired effects")
        yield dict(left=left,right=right,**next(bootstrap(rows,["flip_pp"])))


@torch.inference_mode()
def main(src):
    torch.set_num_threads(1)
    dest=Path(tempfile.mkdtemp(dir=RUN,prefix="analysis15-"))
    print(dest,flush=True)
    lengths,snaps=audit(src)
    data=bank()
    stats,details=[],[]
    for j,rows in data.items():
        low,high=([r[k] for r in rows] for k in (4,5))
        ref1,ref2=[torch.tensor([control(j,s) for s in side],dtype=torch.float64) for side in (low,high)]
        for col,arm in enumerate(("fixed30","fixed42","actuated","pressure")):
            record(rows,ref1[:,col],ref2[:,col],dict(arm=arm,update=0,light=j,seed=0),stats,details)
        for x in snaps:
            if x["light"]!=j:
                continue
            arm,s,t=x["arm"],int(x["seed"]),int(x["update"])
            path=src/arm/f"{s}-{j}-{t}.pt"
            require(digest(path)==x["sha"],"Snapshot")
            snap=torch.load(path,weights_only=True,map_location="cpu")
            a=Agent(0)
            a.online.load_state_dict(snap["online"],strict=True)
            require(weights(a)==x["weights"] and snap["update"]==t,"Weights")
            record(rows,margins(a,low),margins(a,high),dict(arm=arm,update=t,light=j,seed=s),stats,details)
    export(dest/"networks.csv",stats)
    export(dest/"timecourse.csv",list(timecourse(stats)))
    export(dest/"probes.csv",details)
    export(dest/"probe_summary.csv",list(paired(details,["arm","update","probe"])))
    export(dest/"probe_regimes.csv",list(paired(details,["arm","update","regime","probe"])))
    export(dest/"effects.csv",list(contrasts(details)))
    export(dest/"age30.csv",list(summaries(read_rows(src/"scores.csv"))))
    export(dest/"horizons.csv",list(horizons(lengths)))
    save(dest/"audit.json",dict(code=digest(Path(__file__)),plan=digest(src/"plan.json")))
    print("Verified",dest)


if __name__=="__main__":
    main(Path(sys.argv[1]))
