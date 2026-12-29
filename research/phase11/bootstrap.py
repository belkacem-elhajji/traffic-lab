"""Audit the endpoint value difference separately from overlapping rewards."""
import sys
import numpy as np
from pathlib import Path
from statistics import mean

from research.phase9.report import read_rows,grouped
from research.phase11.report import ranks
from research.reporting.phase5 import export,require


def score(g):
    r=np.array([x["reward_gap"] for x in g])
    ref=np.array([x["ref"] for x in g])
    late=np.array([x["late"] for x in g])
    y=np.array([x["gap"] for x in g])
    tail=ref-r
    pred=y-r
    def agree(a,b):
        return int(sum((a>0)==(b>0)))
    def delay(k):
        return sum((x[k]>0)==(x["delay"]<0) for x in g if x["delay"] is not None)
    return dict(n=len(g),reward600=agree(r,ref),target600=agree(y,ref),
                reversals=agree(y,-r),to_wrong=int(sum(((r>0)==(ref>0))&((y>0)!=(ref>0)))),
                to_right=int(sum(((r>0)!=(ref>0))&((y>0)==(ref>0)))),
                residual_agree=agree(pred,tail),residual_mae=mean(abs(pred-tail)),
                zero_tail_mae=mean(abs(tail)),late_reward=agree(r,late),late_boot=agree(pred,late),
                late_target=agree(y,late),delay_n=sum(x["delay"] is not None for x in g),
                delay_reward=delay("reward_gap"),delay_target=delay("gap"),
                late_boot_rank=np.corrcoef(ranks(pred),ranks(late))[0,1] if len(set(pred))>1 else None)


def main(src,dest):
    rows=[r for r in read_rows(src/"targets.csv") if r["seed"]==r["source"] and r["method"]=="full"]
    require(len(rows)==240 and all(x["reward_gap"] and x["gap"] and x["ref"] and x["late"]
           and x["gap"]!=x["reward_gap"] and x["ref"]!=x["reward_gap"] for x in rows),"Ties")
    result=[]
    for fields in ([],["regime"],["phase"],["period"],["seed"]):
        for key,g in grouped(rows,["version",*fields]):
            label=dict.fromkeys(["version","regime","phase","period","seed"],"all")
            label.update(key)
            result.append(dict(**label,**score(g)))
    export(dest/"bootstrap.csv",result)


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
