"""Descriptive comparisons, never optimize or resample individual time steps."""
from pathlib import Path
import tempfile
from statistics import mean,median
import sys
import numpy as np

from research.phase9.report import read_rows,grouped
from research.phase11.report import ranks
from research.reporting.phase5 import require,export,read
from research.phase13.replay import RUN
from research.evaluate import save
from research.baseline import digest


def sign(x):
    return int(x>1e-8)-int(x< -1e-8)


def compare(g,k):
    def score(x):
        if k=="switch":
            return 1
        if k=="hold":
            return -1
        if k in ("pressure","actuated","agent"):
            return 2*x[k]-1
        return sign(x[k])
    valid=[x for x in g if sign(x["delay"]) and score(x)]
    regret=[abs(x["delay"]) if score(x)*x["delay"]>0 else 0 for x in valid]
    return dict(rule=k,n=len(g),switch=sum(score(x)>0 for x in g),non_ties=len(valid),
                delay_correct=sum(score(x)*x["delay"]<0 for x in valid),
                reward_correct=sum(score(x)*x["actual"]>0 for x in g if sign(x["actual"]) and score(x)),
                agree_pressure=sum(score(x)==2*x["pressure"]-1 for x in valid),
                regret=mean(regret) if valid else None)


def summary(rows,decisions):
    for data,fields,methods in ((rows,[],("hold","switch","pressure","actuated","actual",
                                        "undiscounted","common120","common240","first")),
                                (decisions,["arm"],("agent","pressure","actual","undiscounted"))):
        for extra in ([],["regime"],["group"],["phase"],["light"]):
            for key,g in grouped(data,["panel",*fields,*extra]):
                label=dict.fromkeys(["panel","arm","regime","group","phase","light"],"all")
                label.update(key)
                for k in methods:
                    yield dict(**label,**compare(g,k))


def support(rows):
    for fields in ([],["regime"],["seed"]):
        for key,g in grouped(rows,["panel","radius",*fields]):
            label=dict(regime="all",seed="all")
            label.update(key)
            yield dict(**label,n=len(g),both=sum(min(x["hold_n"],x["switch_n"])>=1 for x in g),
                       five_each=sum(min(x["hold_n"],x["switch_n"])>=5 for x in g),
                       neither=sum(not x["hold_n"] and not x["switch_n"] for x in g),
                       median_radius=median(max(x["nearest_hold"],x["nearest_switch"]) for x in g))


def overlap(rows):
    for fields in ([],["seed","light"]):
        for key,g in grouped(rows,fields):
            label=dict(seed="all",light="all")
            label.update(key)
            cells=[b for _,b in grouped(g,["seed","light","phase","age","state"])]
            both=[b for b in cells if len({x["action"] for x in b})==2]
            one=[b for _,b in grouped([x for x in g if x["seconds"]==1],
                                     ["seed","light","phase","age","state","action"]) if len(b)>1]
            yield dict(**label,n=len(g),states=len(cells),both=len(both),both_entries=sum(map(len,both)),
                       repeated_one_second=len(one),
                       different_cost=sum(len({x["initial"] for x in b})>1 for b in one))


def stratified(rows):
    # Random warm-up only. Each cell has the same seed, junction, episode,
    # phase, initial green age and queue-imbalance band.
    raw=[x for x in rows if x["episode"]<=15 and x["age"]==30]
    for key,g in grouped(raw,["seed","light","episode","phase","group"]):
        h=[x for x in g if x["action"]==0]
        s=[x for x in g if x["action"]==1]
        if min(len(h),len(s))<2:
            continue
        def gap(k):
            return mean(x[k] for x in s)-mean(x[k] for x in h)
        yield dict(**key,n=len(g),holds=len(h),switches=len(s),initial=gap("initial"),
                   full=gap("full"),long=gap("long"),pressure=mean(x["pressure"] for x in g))


def signals(cells):
    for key,g in grouped(cells,["group"]):
        yield dict(**key,cells=len(g),n=sum(x["n"] for x in g),
                   **{k:mean(x[k] for x in g) for k in ("initial","full","long","pressure")},
                   full_positive=sum(x["full"]>0 for x in g),long_positive=sum(x["long"]>0 for x in g))


def intervals(rows):
    # Cluster all states and methods on the same traffic trace. Estimates
    # condition on the five fixed model seeds, with paired trace resampling.
    for key,g in grouped(rows,["panel","arm"]):
        blocks=sorted({x["trace"] for x in g})
        require(len(blocks)==12,"Incomplete traces")
        rng=np.random.default_rng(16)
        ix=np.array([np.where(np.array(blocks)%3==t%3)[0] for t in blocks])
        idx=ix[np.arange(len(blocks)),rng.integers(0,4,(5000,12))]
        for k in ("agent","actual","undiscounted"):
            table=[]
            for t in blocks:
                b=[x for x in g if x["trace"]==t and sign(x["delay"]) and
                   (k=="agent" or sign(x[k]))]
                a=compare(b,k)
                p=compare(b,"pressure")
                table.append([a["delay_correct"]-p["delay_correct"],len(b)])
            samples=np.array(table)[idx].sum(1)
            rates=samples[:,0]/samples[:,1]
            yield dict(**key,rule=k,n=sum(x[1] for x in table),
                       delta=sum(x[0] for x in table)/sum(x[1] for x in table),
                       low=np.percentile(rates,2.5),high=np.percentile(rates,97.5))


def gaps(rows):
    for fields in ([],["regime"],["group"],["seed"]):
        for key,g in grouped(rows,["panel","arm",*fields]):
            label=dict(regime="all",group="all",seed="all")
            label.update(key)
            def corr(k):
                y=[x[k] for x in g]
                z=[x["q"] for x in g]
                return float(np.corrcoef(ranks(z),ranks(y))[0,1]) if min(len(set(y)),len(set(z)))>1 else None
            yield dict(**label,n=len(g),mean_gap=mean(x["q"] for x in g),
                       reward_gap=mean(x["actual"] for x in g),pressure_gap=mean(x["pressure_gap"] for x in g),
                       rho_reward=corr("actual"),rho_pressure=corr("pressure_gap"),rho_cost=corr("delay"))


def main(src):
    dest=Path(tempfile.mkdtemp(dir=RUN,prefix="report16-"))
    print(dest,flush=True)
    branches,decisions,replay,neighbors=[read_rows(src/(k+".csv")) for k in
                                       ("branches","decisions","training","support")]
    cells=list(stratified(replay))
    for k,data in dict(summary=summary(branches,decisions),support_summary=support(neighbors),
                       overlap=overlap(replay),cells=cells,signals=signals(cells),
                       effects=intervals(decisions),gaps=gaps(decisions)).items():
        export(dest/(k+".csv"),list(data))
    save(dest/"summary.json",dict(**read(src/"audit.json"),report=digest(Path(__file__))))
    print("Verified",dest)


if __name__=="__main__":
    main(Path(sys.argv[1]))
