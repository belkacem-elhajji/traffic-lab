"""Descriptive calibration, paired errors and crossed bootstrap uncertainty."""
from pathlib import Path
import sys
from statistics import mean,median
import numpy as np

from research.phase9.report import read_rows,grouped
from research.phase11.report import ranks
from research.reporting.phase5 import export,require,METRICS

COMPARISONS={"q":"actual","prefix":"actual","backup":"actual","live_backup":"actual",
             "boot":"tail","live_boot":"tail"}


def stats(g):
    complete=[r for r in g if r["actual"] is not None]
    for pred,ref in COMPARISONS.items():
        if not complete:
            continue
        x=np.array([r[pred] for r in complete])
        y=np.array([r[ref] for r in complete])
        valid=y!=0
        delay=[r for r in complete if r["delay"]!=0]
        yield dict(prediction=pred,reference=ref,total=len(g),complete=len(complete),
                   actual_mean=mean(y),pred_mean=mean(x),bias=mean(x-y),mae=mean(abs(x-y)),
                   median_ae=median(abs(x-y)),zero_mae=mean(abs(y)),
                   rho=np.corrcoef(ranks(x),ranks(y))[0,1] if len(set(x))>1 and len(set(y))>1 else None,
                   true_switch=int(sum(y>0)),pred_switch=int(sum(x>0)),non_ties=int(sum(valid)),
                   agree=int(sum((x[valid]>0)==(y[valid]>0))),
                   regret=mean(abs(y)*((x>0)!=(y>0))),
                   delay_n=len(delay) if ref=="actual" else None,
                   delay_correct=sum((r[pred]>0)==(r["delay"]<0) for r in delay) if ref=="actual" else None,
                   delay_regret=mean(abs(r["delay"])*((r[pred]>0)!=(r["delay"]<0)) for r in delay)
                                if delay and ref=="actual" else None)


def summarize(pairs):
    for fields in ([],["regime"],["seed"],["greedy"],["phase"],["period"],["light"],
                   ["regime","period"],["regime","phase","seed"]):
        for key,g in grouped(pairs,["version",*fields]):
            label=dict.fromkeys(["version","regime","seed","greedy","phase","period","light"],"all")
            label.update(key)
            for row in stats(g):
                yield dict(**label,**row)


def errors(r):
    # All quantities are signed switch minus hold, except delay which is a cost.
    def hit(k):
        return int((r[k]>0)==(r["actual"]>0)) if r["actual"] else None
    def delay(k):
        return int((r[k]>0)==(r["delay"]<0)) if r["delay"] else None
    row=dict(tail_mae=abs(r["boot"]-r["tail"]),zero_mae=abs(r["tail"]),
             extra_mae=abs(r["boot"]-r["tail"])-abs(r["tail"]),
             online_minus_target_mae=abs(r["live_boot"]-r["tail"])-abs(r["boot"]-r["tail"]),
             tail_bias=r["boot"]-r["tail"],q_bias=r["q"]-r["actual"],
             online_hit=hit("q"),prefix_hit=hit("prefix"),backup_hit=hit("backup"),
             live_hit=hit("live_backup"),delay_hit=delay("q"))
    if r["actual"]:
        row.update(backup_delta=hit("backup")-hit("prefix"),live_delta=hit("live_backup")-hit("prefix"))
    if r["delay"]:
        row["delay_delta"]=delay("backup")-delay("prefix")
    return row


def bootstrap(g,fields):
    seeds=sorted({r["seed"] for r in g})
    traces=sorted({r["trace"] for r in g})
    require(len(seeds)==5 and len(traces) in (4,12),"Clusters")
    rng=np.random.default_rng(1201)
    si=rng.integers(0,5,(5000,5,1))
    candidates=np.array([[i for i,t in enumerate(traces) if (t-u)%3==0] for u in traces])
    ti=candidates[np.arange(len(traces)),rng.integers(0,4,(5000,1,len(traces)))]
    for name in fields:
        sums=np.zeros((5,len(traces)))
        count=np.zeros_like(sums)
        for r in g:
            if r.get(name) is not None:
                k=seeds.index(r["seed"]),traces.index(r["trace"])
                sums[k]+=r[name]
                count[k]+=1
        if not count.sum():
            continue
        denom=count[si,ti].sum((1,2))
        good=denom>0
        estimates=sums[si,ti].sum((1,2))[good]/denom[good]
        yield dict(metric=name,n=int(count.sum()),mean=sums.sum()/count.sum(),
                   low=np.percentile(estimates,2.5),high=np.percentile(estimates,97.5),
                   valid_draws=int(good.sum()))


def uncertainty(pairs):
    for fields in ([],["regime"],["period"]):
        for key,g in grouped(pairs,["version",*fields]):
            label=dict(version=key["version"],regime=key.get("regime","all"),period=key.get("period","all"))
            rows=[dict(seed=r["seed"],trace=r["trace"],**(errors(r) if r["actual"] is not None else {})) for r in g]
            for row in bootstrap(rows,sorted(set().union(*rows)-{"seed","trace"})):
                yield dict(**label,**row)


def calibration(arms):
    for fields in ([],["regime"],["period"],["action"],["greedy","action"]):
        for key,g in grouped(arms,["version",*fields]):
            label=dict.fromkeys(["version","regime","period","action","greedy"],"all")
            label.update(key)
            for x,y in (("q","actual"),("target","remainder"),("online","remainder"),
                        ("backup","actual"),("prefix","actual")):
                valid=[r for r in g if r[y] is not None]
                if not valid:
                    continue
                yield dict(**label,pred=x,ref=y,n=len(valid),total=len(g),
                           predicted=mean(r[x] for r in valid),realized=mean(r[y] for r in valid),
                           bias=mean(r[x]-r[y] for r in valid),mae=mean(abs(r[x]-r[y]) for r in valid))


def service(rows):
    for key,g in grouped(rows,["method","regime"]):
        out=dict(**key,n=len(g),failed=sum(r["status"]!="ok" for r in g))
        for metric in (*METRICS,"mean_green_s","at_cap_pct","teleports","collision_samples"):
            vals=[r[metric] for r in g]
            out[metric]=None if None in vals else mean(vals)
        yield out


def main(dest):
    pairs,arms,traffic=[read_rows(dest/(n+".csv")) for n in ("pairs","arms","traffic")]
    require((len(pairs),len(arms),len(traffic))==(240,480,288),"Incomplete")
    export(dest/"summary.csv",list(summarize(pairs)))
    export(dest/"uncertainty.csv",list(uncertainty(pairs)))
    export(dest/"calibration.csv",list(calibration(arms)))
    export(dest/"service.csv",list(service(traffic)))
    failures=[x for x in arms if x["unfinished"]]
    if failures:
        export(dest/"failures.csv",failures)
    print("Verified",dest)


if __name__=="__main__":
    main(Path(sys.argv[1]))
