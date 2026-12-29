"""Summarize frozen drift, replay exposure and reward rankings."""
from pathlib import Path
from statistics import mean
import sys
import tempfile

from research.baseline import digest
from research.evaluate import save
from research.phase9.report import read_rows,grouped
from research.phase12.report import bootstrap
from research.phase13.replay import RUN,DATA
from research.reporting.phase5 import read,export,require


def direction(x):
    return int(x>1e-8)-int(x< -1e-8)


def drift_summary(rows):
    for fields in ([],["period"],["origin"],["regime"],["seed"],["phase"],["light"],
                   ["period","seed","regime","phase"]):
        for key,g in grouped(rows,["version","episode",*fields]):
            label=dict.fromkeys(["version","episode","origin","period","seed","regime","phase","light"],"all")
            label.update(key)
            yield dict(**label,n=len(g),holds=sum(x["gap"]<=0 for x in g),
                       **{k:mean(x[k] for x in g) for k in ("hold","switch","gap","target_gap")})


def replay_summary(beh,comp):
    lookup={(x["version"],x["episode"],x["kind"],x["period"],x["seed"],x["light"]):x for x in comp}
    for fields in ([],["period"],["seed"]):
        for k,g in grouped([x for x in beh if x["age"]==30],["version","episode",*fields]):
            label=dict(period="all",seed="all")
            label.update(k)
            greedy=sum(x["greedy"] for x in g)
            holds=sum(x["holds"] for x in g)
            row=dict(**label,greedy=greedy,holds=holds,hold_pct=100*holds/greedy if greedy else None)
            for name in ("draw","buffer","new"):
                b=[lookup[x["version"],x["episode"],name,x["period"],x["seed"],x["light"]] for x in g]
                for f in ("n","hold","warm","age30","hold30","surge","directional","light_demand"):
                    row[name+"_"+f]=sum(x[f] for x in b) if f=="n" else mean(x[f] for x in b)
            yield row


def initial(rows):
    groups={}
    for k,g in grouped(rows,["version","period"]):
        signature=[{f:x[f] for f in x if f not in ("version","period")} for x in g]
        groups[k["version"],k["period"]]=signature
    unique=groups[8,250]
    require(len(groups)==4 and all(v==unique for v in groups.values()) and len(unique)==1280,"Initial samples")
    for fields in ([],["age30"],["seed","light"]):
        for k,g in grouped(unique,["action",*fields]):
            row=dict(seed="all",light="all",age30="all")
            row.update(k)
            yield dict(**row,n=len(g),**{f:mean(x[f] for x in g) for f in
                       ("q","hard_s","full_s","hard_r","full_r","hard","full")},
                       hard_push=mean(max(-1,min(1,x["hard"]-x["q"])) for x in g),
                       full_push=mean(max(-1,min(1,x["full"]-x["q"])) for x in g))


def rewards(rows):
    for fields in ([],["regime"],["period"],["seed"],["phase"]):
        for k,g in grouped(rows,["version",*fields]):
            label=dict.fromkeys(["version","regime","period","seed","phase"],"all")
            label.update(k)
            for f in ("actual","halted","pending","undiscounted","halt_only",
                      "common33","common120","common600","prefix"):
                good=[x for x in g if direction(x[f]) and direction(x["delay"])]
                yield dict(**label,method=f,n=len(g),switch=sum(direction(x[f])>0 for x in g),
                           gap=mean(x[f] for x in g),non_ties=len(good),
                           changed=sum(direction(x[f])!=direction(x["actual"]) for x in good),
                           agree_delay=sum(direction(x[f])==-direction(x["delay"]) for x in good))


def intervals(drift,paired,rew):
    for k,g in grouped(drift,["version","episode"]):
        for x in g:
            x["held"]=int(x["gap"]<=0)
        for row in bootstrap(g,["gap","held"]):
            yield dict(**k,**row)
    for k,g in grouped(paired,["version"]):
        for x in g:
            x["hard_minus_full"]=x["hard_gap"]-x["full_gap"]
        for row in bootstrap(g,["hard_gap","full_gap","hard_minus_full"]):
            yield dict(**k,episode="init_probe",**row)
    for k,g in grouped(rew,["version"]):
        for x in g:
            for field in ("undiscounted","halted"):
                if direction(x[field]) and direction(x["delay"]) and direction(x["actual"]):
                    x[field+"_delta"]=int(x[field]*x["delay"]<0)-int(x["actual"]*x["delay"]<0)
        for row in bootstrap(g,["undiscounted_delta","halted_delta"]):
            yield dict(**k,episode="reward",**row)


def main(src,b,c):
    out=Path(tempfile.mkdtemp(dir=RUN,prefix="analysis13-"))
    print(out,flush=True)
    drift=read_rows(src/"drift.csv")
    reward=read_rows(b/"rewards.csv")
    paired=read_rows(c/"paired.csv")
    comp=read_rows(src/"composition.csv")
    require(len(drift)==1920 and sum(x["n"] for x in comp if x["kind"]=="draw")==11520000,"Samples")
    own={(r["version"],r["seed"],r["period"],r["trace"]):r["q"] for r in read_rows(DATA/"pairs.csv")}
    for x in drift:
        if x["version"]==x["origin"] and x["episode"]==30:
            require(abs(own[x["version"],x["seed"],x["period"],x["trace"]]-x["gap"])<.002,"Final margin")
    for k,g in grouped(comp,["version"]):
        draws=[x for x in g if x["kind"]=="draw"]
        require(round(sum(x["warm"]*x["n"]/100 for x in draws))==
                {8:3761455,10:3131185}[k["version"]],"Warm sample totals")
    export(out/"initial.csv",list(initial(read_rows(src/"first.csv"))))
    export(out/"checkpoints.csv",list(drift_summary(drift)))
    export(out/"exposure.csv",list(replay_summary(read_rows(src/"behavior.csv"),comp)))
    export(out/"reward_summary.csv",list(rewards(reward)))
    export(out/"uncertainty.csv",list(intervals(drift,paired,reward)))
    save(out/"summary.json",dict(replay=read(src/"audit.json"),reward=read(b/"audit.json"),
                                 paired=read(c/"audit.json"),code=digest(Path(__file__))))
    print("Verified",out)


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
