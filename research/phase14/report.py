"""Audit snapshots, actual horizon exposure and matched frozen decisions."""
from pathlib import Path
from statistics import mean
import sys
import tempfile

import torch

from research.baseline import digest
from research.ddqn import Agent
from research.evaluate import save
from research.phase9.report import read_rows,grouped
from research.phase9.sensitivity import margins
from research.phase10.correction import free
from research.phase12.report import bootstrap
from research.phase14.pilot import RUN,MARKS,ARMS
from research.reporting.phase5 import export,require,read
from research.train import weights


def summaries(rows):
    for fields in ([],["seed"],["regime"],["light"],["origin"],["phase"],["seed","light"]):
        for key,g in grouped(rows,["arm","update",*fields]):
            label=dict.fromkeys(["arm","update","seed","regime","light","origin","phase"],"all")
            label.update(key)
            yield dict(**label,n=len(g),holds=sum(x["held"] for x in g),hold_pct=100*mean(x["held"] for x in g),
                       gap=mean(x["gap"] for x in g),hold_q=mean(x["hold"] for x in g),
                       switch_q=mean(x["switch"] for x in g))


def paired(rows):
    key=lambda x:tuple(x[k] for k in ("seed","trace","period","origin","update"))
    lookup={(r["arm"],key(r)):r for r in rows}
    require(len(lookup)==3*len(MARKS)*240,"Coverage")
    for left,right in (("C","B"),("C","A"),("B","A")):
        for step in MARKS:
            diffs=[]
            for x in rows:
                if x["arm"]==left and x["update"]==step:
                    y=lookup[right,key(x)]
                    diffs.append(dict(seed=x["seed"],trace=x["trace"],hold_pp=100*(x["held"]-y["held"]),
                                      gap=x["gap"]-y["gap"],different=abs(x["held"]-y["held"])))
            require(len(diffs)==240,"Bank")
            for r in bootstrap(diffs,["hold_pp","gap","different"]):
                yield dict(left=left,right=right,update=step,**r)


def horizons(rows):
    for fields in ([],["action"],["through","action"],["seed","light","action"]):
        for key,g in grouped(rows,["arm",*fields]):
            label=dict.fromkeys(["arm","action","through","seed","light"],"all")
            label.update(key)
            n=sum(x["n"] for x in g)
            def avg(fn):
                return sum(fn(x)*x["n"] for x in g)/n
            def quantile(p):
                count=p*n
                for x in sorted(g,key=lambda x:x["seconds"]):
                    count-=x["n"]
                    if count<=0:
                        return x["seconds"]
            yield dict(**label,draws=n,mean_s=avg(lambda x:x["seconds"]),median=quantile(.5),
                       p95=quantile(.95),cut_pct=avg(lambda x:x["cut"]*100),
                       extended_pct=avg(lambda x:x["extended"]*100),
                       short_terminal_pct=avg(lambda x:100*(x["seconds"]<120 and x["terminal"])),
                       short_nonterminal_pct=avg(lambda x:100*(x["seconds"]<120 and not x["terminal"])))


@torch.inference_mode()
def secondary(folder,snapshots):
    source=RUN/"phase9-4w2bgu5z/bank.json"
    require(digest(source)==read(RUN/"analysis10-k9rrc0q8/audit.json")["bank"],"External bank")
    bank={"J1":[],"J2":[]}
    for _,j,_,trace,_,_,name,x,_ in read(source):
        if name=="real":
            free(x)
            require(2000<=trace<2012,"Split")
            bank[j].append(x)
    require(sum(map(len,bank.values()))==4418,"Bank size")
    for row in snapshots:
        arm,seed,j,step=row["arm"],int(row["seed"]),row["light"],int(row["update"])
        file=folder/arm/f"{seed}-{j}-{step}.pt"
        require(digest(file)==row["sha"],"Snapshot")
        data=torch.load(file,map_location="cpu",weights_only=True)
        a=Agent(0)
        a.online.load_state_dict(data["online"],strict=True)
        require(weights(a)==row["weights"] and data["update"]==step,"Snapshot data")
        for lo,hi in ((30,30),(31,44),(45,59)):
            subset=[x for x in bank[j] if lo<=30+round(x[-1]*30)<=hi]
            gap=margins(a,subset)
            yield dict(arm=arm,seed=seed,light=j,update=step,age_low=lo,age_high=hi,n=len(gap),
                       holds=int((gap<=0).sum()),gap=float(gap.mean()))


def main(folder):
    torch.set_num_threads(1)
    done=read(folder/"complete.json")
    require(done["matches"]==20 and done["plan"]==digest(folder/"plan.json"),"Replay replication")
    dest=Path(tempfile.mkdtemp(dir=RUN,prefix="analysis14-"))
    print(dest,flush=True)
    scores,lengths,snaps=[read_rows(folder/(k+".csv")) for k in ("scores","lengths","snapshots")]
    require(len(snaps)==210,"Snapshots")
    for arm in ARMS:
        require(sum(x["n"] for x in lengths if x["arm"]==arm)==192000,"Draw count")
    for key,g in grouped(snaps,["seed","light"]):
        require(len({x["weights"] for x in g if x["update"]==0})==1,"Initial mismatch")
    export(dest/"summary.csv",list(summaries(scores)))
    export(dest/"effects.csv",list(paired(scores)))
    export(dest/"horizons.csv",list(horizons(lengths)))
    export(dest/"ages.csv",list(secondary(folder,snaps)))
    save(dest/"audit.json",dict(**done,report=digest(Path(__file__))))
    print("Verified",dest)


if __name__=="__main__":
    main(Path(sys.argv[1]))
