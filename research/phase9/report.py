"""Aggregate paired action tests and descriptive off-policy exposure."""
from collections import defaultdict
import csv
from pathlib import Path
from statistics import mean
import sys
import tempfile

from research.baseline import ROOT
from research.reporting.phase5 import export, require


def read_rows(path):
    def number(x):
        if not x:
            return None
        try:
            return float(x)
        except ValueError:
            return x
    with path.open(newline="") as fp:
        return [{k:number(v) for k,v in row.items()} for row in csv.DictReader(fp)]


def grouped(rows, fields):
    groups = defaultdict(list)
    for row in rows:
        groups[tuple(row[k] for k in fields)].append(row)
    for key, block in groups.items():
        yield dict(zip(fields,key)), block


def total(rows,k):
    return sum(r[k] for r in rows)


def paired(rows, fields):
    for key,g in grouped(rows,fields):
        count = total(g,"n")
        row = dict(**key,n=int(count))
        for k in ("low_switch","high_switch","flips","to_switch","to_hold"):
            row[k] = int(total(g,k))
        row["flip_pct"] = round(100*row["flips"]/count,3)
        for k in ("mean_margin","mean_abs_margin","margin_change","abs_change"):
            row[k] = None if g[0][k] is None else round(sum(x[k]*x["n"] for x in g)/count,5)
        yield row


def window_stats(g):
    known = [r for r in g if r["observed_diff"] is not None]
    return dict(n=len(g),mixed=sum(x["random"]>0 for x in g),
                mixed_pct=round(100*mean(x["random"]>0 for x in g),2),
                mean_opportunities=round(mean(x["opportunities"] for x in g),2),
                either_mixed=sum(x["random"]+x["peer_random"]>0 for x in g),
                final_disagree=sum(x["final_diff"]>0 for x in g),
                observed_n=len(known),observed_mixed=sum(x["random"]>0 for x in known),
                observed_disagree=sum(x["observed_diff"]>0 for x in known),
                mean_cost120=round(mean(x["cost120"] for x in g),2))


def contrast(rows, field):
    # Only starts allowing 120 seconds before demand ends. Stratify on pre-choice variables.
    rows = [r for r in rows if r["t"]<=1380 and r["opportunities"]>0]
    diff, weight = [], []
    for _,g in grouped(rows,["period","seed","light","episode","action","time_bin"]):
        yes = [x["cost120"] for x in g if x[field]]
        no = [x["cost120"] for x in g if not x[field]]
        if yes and no:
            diff.append(mean(yes)-mean(no))
            weight.append(len(g))
    treated = [x["cost120"] for x in rows if x[field]]
    other = [x["cost120"] for x in rows if not x[field]]
    return dict(exposure=field,n=len(rows),exposed=len(treated),unadjusted=mean(treated)-mean(other),
                overlap=sum(weight),strata=len(diff),
                stratified=sum(x*y for x,y in zip(diff,weight))/sum(weight))


def main(probes, explore):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs", prefix="analysis9-"))
    print(dest)
    rows = read_rows(probes/"sensitivity.csv")
    for fields,name in ((["period","probe"],"overall"),(["period","probe","regime"],"regime"),
                        (["period","seed","regime","light","probe"],"seed_by_regime"),
                        (["period","seed","light","probe"],"by_agent")):
        export(dest/(name+".csv"),list(paired(rows, fields)))
    data = read_rows(explore/"windows.csv")
    draws = read_rows(explore/"draws.csv")
    for row in data:
        row["time_bin"] = int(row["t"]//300)
        row["mixed"] = int(row["random"]>0)
        row["band"] = "early" if row["episode"]<=20 else ("middle" if row["episode"]<=25 else "late")
        n = row["opportunities"]
        row["opportunity_band"] = "0" if not n else ("1-4" if n<=4 else ("5-19" if n<20 else "20+"))
    for name,fields in (("schedule",["band","regime"]),("behavior",["band","initial_random","action"]),
                        ("opportunity",["band","opportunity_band"]),("episodes",["period","episode"]),
                        ("exposure",["period","seed","light"])):
        export(dest/(name+".csv"),[dict(**k,**window_stats(g)) for k,g in grouped(data,fields)])
    for name in ("early","middle","late","all"):
        print(name,window_stats([r for r in data if name=="all" or r["band"]==name]))
    for p in (250,1000,"all"):
        g = [r for r in data if p=="all" or r["period"]==p]
        w = [r for r in draws if p=="all" or r["period"]==p]
        denom=total(w,"draws")
        require(total(g,"draws")+total(w,"warm_draws")==denom, "Draw drift")
        print(p,denom,total(w,"warm_draws"),total(w,"warm_mixed")+sum(r["draws"]*r["mixed"] for r in g))
    contrasts = []
    for regime in ("light","directional","surge","all"):
        g = [r for r in data if regime=="all" or r["regime"]==regime]
        for field in ("mixed","first_random"):
            contrasts.append(dict(regime=regime,**contrast(g,field)))
    export(dest/"contrasts.csv",contrasts)
    print(contrasts[-2:])


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
