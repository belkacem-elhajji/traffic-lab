"""Descriptive paired comparisons. Resample whole seed and demand clusters."""
import sys
import tempfile
from pathlib import Path
from statistics import mean

import numpy as np

from research.baseline import ROOT,digest
from research.evaluate import save
from research.phase9.report import read_rows,grouped
from research.reporting.phase5 import export,require,read


def ranks(x):
    _,index,counts=np.unique(x,return_inverse=True,return_counts=True)
    return (np.cumsum(counts)-(counts-1)/2)[index]


def stats(g):
    pred=np.array([r["gap"] for r in g])
    ref=np.array([r["ref"] for r in g])
    late=np.array([r["late"] for r in g])
    ok=[r for r in g if r["delay"] is not None and r["delay"]!=0]
    def agree(x):
        valid=x!=0
        return float(np.mean((pred[valid]>0)==(x[valid]>0))) if valid.any() else None
    def avg(k):
        return mean(x[k] for x in g)
    return dict(n=len(g),switch_pct=100*np.mean(pred>0),mean_gap=pred.mean(),
                rank_rho=np.corrcoef(ranks(pred),ranks(ref))[0,1] if len(set(pred))>1 and len(set(ref))>1 else None,
                agree600=agree(ref),agree_late=agree(late),
                regret=np.mean(np.abs(ref)*((pred>0)!=(ref>0))),
                delay_n=len(ok),delay_agree=mean((r["gap"]>0)==(r["delay"]<0) for r in ok) if ok else None,
                hold_s=avg("hold_s"),switch_s=avg("switch_s"),hold_discount=avg("hold_discount"),
                switch_discount=avg("switch_discount"),mass120=avg("mass120"),
                discounted_s=avg("discounted_s"),changed=avg("changed"))


def contrasts(rows):
    # Both target-copy periods stay together. Average policy/donor replicates inside cells.
    for criteria in (["version"],["version","regime"]):
        for key,g in grouped(rows,criteria):
            seeds=sorted({x["source"] for x in g})
            traces=sorted({x["trace"] for x in g})
            rng=np.random.default_rng(1107)
            ss=rng.integers(0,5,(5000,5,1))
            ix=np.array([np.where(np.array(traces)%3==t%3)[0] for t in traces])
            tt=ix[np.arange(len(traces)),rng.integers(0,4,(5000,1,len(traces)))]
            arr={}
            for m,block in grouped(g,["method"]):
                a=np.zeros((5,len(traces),4))
                for cell,sub in grouped(block,["source","trace"]):
                    k=seeds.index(cell["source"]),traces.index(cell["trace"])
                    z=stats(sub)
                    a[k]=z["agree600"],z["agree_late"],z["regret"],z["switch_pct"]
                arr[m["method"]]=a
            for x,y in [("hard","full"),("half","full"),("retain90","full"),
                        ("shuffle","full"),("hard","shuffle")]:
                if x not in arr or y not in arr:
                    continue
                delta=arr[x]-arr[y]
                boot=delta[ss,tt].mean(axis=(1,2))
                for i,label in enumerate(("agree600","agree_late","regret","switch_pct")):
                    yield dict(version=key["version"],regime=key.get("regime","all"),
                               left=x,right=y,metric=label,delta=delta[:,:,i].mean(),
                               low=np.percentile(boot[:,i],2.5),high=np.percentile(boot[:,i],97.5))


def replay(logs):
    for fields in (["version"],["version","action"],["version","episode"],["version","regime","phase"]):
        for key,g in grouped(logs,fields):
            label=dict.fromkeys(["version","episode","regime","action","phase"],"all")
            label.update(key)
            edges=sum(x["partners"] for x in g)
            if not edges:
                continue
            def avg(k):
                return sum(x["partners"]*x[k] for x in g)/edges
            require(sum(x["control_s_sum"] for x in g)==sum(x["partners"]*x["hard_s"] for x in g),"Balance")
            yield dict(**label,n=len(g),supported=sum(x["partners"]>0 for x in g),swaps=edges//2,
                       hard_all_s=mean(x["hard_s"] for x in g),hard_matched_s=avg("hard_s"),
                       full_s=avg("full_s"),full=avg("full"),hard=avg("hard"),
                       shuffled=sum(x["control_sum"] for x in g)/edges)


def main(src):
    dest=Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="analysis11-"))
    print(dest,flush=True)
    rows=read_rows(src/"targets.csv")
    logs=read_rows(src/"replay.csv")
    require(len(rows)==9600 and len(logs)>0,"Data")
    matched=[r for r in rows if r["seed"]==r["source"] and r["method"]!="shuffle"]
    full=[r for r in matched if r["method"]=="full"]
    require(len(full)==240 and len({(r["version"],r["seed"],r["period"],r["trace"]) for r in full})==240,"Cells")
    require(all(r["late"] and r["ref"] for r in full),"Ties")
    q=[dict(r,method="online",gap=r["qgap"]) for r in full]
    for name,g in (("matched",matched),("crossed",rows)):
        summaries=[]
        for fields in ([],["period"],["regime"],["phase"],["light"],["seed"],["regime","phase","seed","period"]):
            for key,sub in grouped(g,["version","method",*fields]):
                label=dict.fromkeys(["version","method","period","regime","phase","light","seed"],"all")
                label.update(key)
                summaries.append(dict(**label,**stats(sub)))
        export(dest/(name+".csv"),summaries)
        export(dest/(name+"_effects.csv"),list(contrasts(g)))
    for key,g in grouped(rows,["version","source","trace","period"]):
        hard=[r for r in g if r["method"]=="hard"]
        shuffled=[r for r in g if r["method"]=="shuffle"]
        require(sorted((r["hold_s"],r["switch_s"]) for r in hard for _ in range(4))==
                sorted((r["hold_s"],r["switch_s"]) for r in shuffled),"Duration match")
    export(dest/"online.csv",[dict(**k,**{x:v for x,v in stats(g).items() if x in
           ("n","switch_pct","mean_gap","rank_rho","agree600","agree_late","regret","delay_agree")})
           for k,g in grouped(q,["version","regime"])])
    export(dest/"swaps.csv",list(replay(logs)))
    export(dest/"errors.csv",[r for r in matched if (r["gap"]>0)!=(r["ref"]>0) or r["unfinished"]])
    save(dest/"summary.json",dict(source=read(src/"audit.json"),report=digest(Path(__file__))))
    print("Verified",dest)


if __name__=="__main__":
    main(Path(sys.argv[1]))
