"""Separate common endpoint bias from differences in prediction errors."""
from pathlib import Path
from statistics import mean
import sys
import math

from research.phase9.report import read_rows,grouped
from research.reporting.phase5 import require,export
from research.phase12.report import bootstrap


def breakdown(h,s):
    # Identity for d_s*error_s - d_h*error_h.
    eh=h["target"]-h["remainder"]
    es=s["target"]-s["remainder"]
    common=(s["discount"]-h["discount"])*(es+eh)/2
    differential=(s["discount"]+h["discount"])*(es-eh)/2
    total=(s["backup"]-h["backup"])-(s["actual"]-h["actual"])
    require(math.isclose(common+differential,total,abs_tol=1e-6),"Error identity")
    return common,differential


def decompose(arms):
    rows=[]
    for key,g in grouped(arms,["version","period","seed","trace"]):
        h,s=sorted(g,key=lambda r:r["action"])
        if h["unfinished"] or s["unfinished"]:
            continue
        common,diff=breakdown(h,s)
        prefix=s["prefix"]-h["prefix"]
        y=s["actual"]-h["actual"]
        target=s["backup"]-h["backup"]
        rows.append(dict(**key,regime=s["regime"],equal=int(s["seconds"]==h["seconds"]),
                         delta_s=s["seconds"]-h["seconds"],common=common,differential=diff,
                         error=common+diff,correct=int((target>0)==(y>0)),
                         prefix_correct=int((prefix>0)==(y>0)),decisive=int(y!=0),
                         reversed=int((prefix>0)!=(target>0))))
    return rows


def by_duration(rows):
    for key,g in grouped(rows,["version","equal"]):
        yield dict(**key,n=len(g),abs_time_gap=mean(abs(r["delta_s"]) for r in g),
                   common_abs=mean(abs(r["common"]) for r in g),
                   differential_abs=mean(abs(r["differential"]) for r in g),
                   mae=mean(abs(r["error"]) for r in g),
                   non_ties=sum(r["decisive"] for r in g),
                   prefix_correct=sum(r["prefix_correct"]*r["decisive"] for r in g),
                   correct=sum(r["correct"]*r["decisive"] for r in g),
                   reversed=sum(r["reversed"] for r in g))


def service_deltas(rows):
    table={(r["method"],r["seed"],r["trace"]):r for r in rows}
    learned=[r for r in rows if r["seed"]]
    for key,g in grouped(learned,["method","regime"]):
        for ref in ("fixed30","native","pressure","actuated"):
            block=[]
            for r in g:
                b=table[ref,0,r["trace"]]
                block.append(dict(seed=r["seed"],trace=r["trace"],
                                  completion_pct=r["completion_pct"]-b["completion_pct"],
                                  mean_delay_s=None if r["unfinished"] or b["unfinished"] else
                                  r["mean_delay_s"]-b["mean_delay_s"]))
            fields=["completion_pct"]
            if all(x["mean_delay_s"] is not None for x in block):
                fields.append("mean_delay_s")
            for row in bootstrap(block,fields):
                yield dict(**key,baseline=ref,**row)


def main(dest):
    rows=decompose(read_rows(dest/"arms.csv"))
    export(dest/"decomposition.csv",rows)
    export(dest/"duration.csv",list(by_duration(rows)))
    export(dest/"service_deltas.csv",list(service_deltas(read_rows(dest/"traffic.csv"))))


if __name__=="__main__":
    main(Path(sys.argv[1]))
