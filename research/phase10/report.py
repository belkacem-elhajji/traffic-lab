"""Paired validation audit. Only reads existing runs and writes a new analysis."""
from collections import defaultdict
from pathlib import Path
from statistics import mean
import sys
import tempfile
import torch

from research.baseline import ROOT, digest
from research.evaluate import save
from research.phase6.report import diagnostics
from research.phase8.report import verify_windows
from research.phase9.sensitivity import SRC, PRE, evidence, describe, margins
from research.phase9.report import paired, grouped, read_rows
from research.reporting.phase5 import export, read, require, interval, METRICS
from research.train import Pair, weights

MINIMUM = ROOT/"runs/fixed30-mzk17zby"
BANK = ROOT/"runs/phase9-4w2bgu5z"


def lookup(folder):
    result = {}
    for p in sorted(folder.glob("*/manifest.json")):
        r = read(p)
        key = r["policy"],r["seed"]
        require(key not in result, "Duplicate run")
        result[key] = r,p.parent
    return result


def compare(r, ref, path, case):
    for k in ("seed","scheduled","inputs","config","code","arguments","sumo","python"):
        require(r[k]==ref[k],"Mismatch "+k)
    require(digest(path/case["route"])==case["sha256"],"Trace")
    require((r["status"]=="ok") == (r["unfinished"]==0) == ("mean_delay_s" in r),"Service")
    require(not r["teleports"] and not r["collision_samples"],"Safety incident")


def training(folder,plan,current,prior,dest):
    stages, hist, models = [], [], {}
    for p in plan["periods"]:
        for s in plan["seeds"]:
            pair, ep = Pair.restore(folder/str(p)/f"seed-{s}-ep-30.pt",digest(folder/"plan.json"))
            require(ep==30 and pair.seed==s,"Checkpoint")
            models[p,s]=pair.agents
            for j,a in pair.agents.items():
                before=pair.initial[j]
                for i,c in enumerate(plan["cases"][15:30],16):
                    key=f"train-{p}-{s}",c["seed"]
                    r,path=current[key]
                    old,base=prior[key]
                    compare(r,old,path,c)
                    if i==16:
                        for name in ("signals.csv","queues.csv"):
                            require(digest(path/name)==digest(base/name),"Prefix")
                    info=r["adapter"][j]
                    verify_windows(path,j,info)
                    log=read(path/"learning.json")
                    row=log["agents"][j]
                    ref=read(base/"learning.json")["agents"][j]
                    require(info["before"]==info["after"]==before and
                            info["epsilon_end"]==old["adapter"][j]["epsilon_end"] and
                            row["copies"]==ref["copies"] and
                            row["updates"]==ref["updates"]==150*(i-15),"Schedule")
                    before=row["after"]
                    label=dict(period=p,seed=s,light=j,episode=i)
                    stages.append(dict(**label,status=r["status"],unfinished=r["unfinished"],
                                       epsilon=info["epsilon_end"],random=info["random_actions"],
                                       windows=info["windows"],omitted=info["omitted"],
                                       copies=str(row["copies"]),updates=row["updates"],loss=row["mean_loss"]))
                    draws=log["horizons"][j]
                    require(sum(x[-1] for x in draws)==150*128,"Draws")
                    for warm,full,used,cut,one,terminal,n in draws:
                        require(0<used<=full and cut==(used<full) and (terminal or full>=120),"Horizon")
                        hist.append(dict(**label,warm=warm,full=full,used=used,cut=cut,
                                         one=one,terminal_window=terminal,n=n))
                require(weights(a)==before and a.updates==2250,"Weights")
            torch.save({j:a.online.state_dict() for j,a in pair.agents.items()},
                       dest/f"cut-{p}-seed-{s}.pt")
    export(dest/"training.csv",stages)
    export(dest/"histogram.csv",hist)
    summary=[]
    for fields in ([],["period"],["period","warm"],["period","episode"],["period","seed","light"]):
        for key,g in grouped(hist,fields):
            count=sum(x["n"] for x in g)
            def avg(fn):
                return round(sum(fn(x)*x["n"] for x in g)/count,4)
            def quantile(q):
                left=count*q
                for x in sorted(g,key=lambda r:r["used"]):
                    left-=x["n"]
                    if left<=0:
                        return x["used"]
            row=dict.fromkeys(["period","warm","episode","seed","light"],"all")
            row.update(key)
            summary.append(dict(**row,draws=count,nominal=avg(lambda x:x["full"]),
                                effective=avg(lambda x:x["used"]),median=quantile(.5),p95=quantile(.95),
                                cut_pct=avg(lambda x:100*x["cut"]),
                                one_pct=avg(lambda x:100*x["one"]),at120_pct=avg(lambda x:100*(x["used"]>=120)),
                                nominal_short_pct=avg(lambda x:100*(x["full"]<120))))
    export(dest/"horizons.csv",summary)
    return models


def validation(plan,current,prior,models,dest):
    fixed,other=lookup(MINIMUM),lookup(PRE)
    rows=[]
    for c in plan["cases"][30:]:
        t=c["seed"]
        base=fixed["fixed30",t]
        entries=[("fixed30",0,base)]+[(k,0,other[k,t]) for k in plan["baselines"]]
        for p,s in models:
            key=f"validation-{p}-{s}",t
            entries.extend([(f"old{p}",s,prior[key]),(f"cut{p}",s,current[key])])
        for method,s,(r,path) in entries:
            compare(r,base[0],path,c)
            diag=diagnostics(path,r if s else {k:v for k,v in r.items() if k!="adapter"})
            if method.startswith("cut"):
                for j,a in models[int(method[3:]),s].items():
                    x=r["adapter"][j]
                    require(weights(a)==x["before"]==x["after"] and
                            x["epsilon_end"]==x["random_actions"]==0,"Frozen")
                    data=read(path/(j+"-intervals.json"))
                    if data:
                        gap=margins(a,[x["state"] for x in data])
                        require((gap>0).tolist()==[bool(x["action"]) for x in data],"Choices")
            row=dict(method=method,seed=s,regime=c["regime"],trace=c["demand"],status=r["status"],
                     scheduled=r["scheduled"],arrived=r["arrived"],pending=r["scheduled"]-r["departed"],
                     completion_pct=100*r["arrived_at_horizon"]/r["scheduled"],
                     teleports=r["teleports"],collision_samples=r["collision_samples"],**diag)
            row.update({k:r.get(k) for k in METRICS if k!="completion_pct"})
            rows.append(row)
    export(dest/"validation.csv",rows)
    failures=[dict(method=r["method"],seed=r["seed"],trace=r["trace"],
                                     unfinished=r["unfinished"],pending=r["pending"])
                                 for r in rows if r["status"]!="ok"]
    if failures:
        export(dest/"failures.csv",failures)
    summary,effects=[],[]
    for key,g in grouped(rows,["regime","method"]):
        out=dict(**key,n=len(g),failed=sum(x["status"]!="ok" for x in g))
        for metric in (*METRICS,"mean_green_s","forced_pct"):
            vals=[x[metric] for x in g]
            out[metric]=None if None in vals else round(mean(vals),3)
        summary.append(out)
    export(dest/"summary.csv",summary)
    data={(x["method"],x["seed"],x["trace"]):x for x in rows}
    for key,g in grouped(rows,["regime"]):
        traces=sorted({x["trace"] for x in g})
        for p in plan["periods"]:
            for baseline in (f"old{p}","fixed30",*plan["baselines"]):
                for metric in (*METRICS,"forced_pct"):
                    def diff(s,t):
                        x=data[f"cut{p}",s,t][metric]
                        y=data[baseline,s if baseline.startswith("old") else 0,t][metric]
                        return None if None in (x,y) else x-y
                    mat=[[diff(s,t) for t in traces] for s in plan["seeds"]]
                    valid=all(None not in row for row in mat)
                    delta,lo,hi=interval(mat) if valid else (None,)*3
                    effects.append(dict(**key,period=p,baseline=baseline,metric=metric,
                                        delta=delta,lower=lo,upper=hi))
    export(dest/"effects.csv",effects)


def sensitivity(models,dest):
    bank=defaultdict(list)
    require(read(BANK/"sensitivity.json")["source"]==digest(SRC/"plan.json"),"Bank")
    for regime,j,phase,t,_,_,probe,x,y in read(BANK/"bank.json"):
        require(x[12:]==y[12:] and 2000<=t<=2011,"Probe")
        bank[regime,j,phase,t,probe].append((x,y))
    rows=[]
    for (regime,j,phase,t,probe),pairs in bank.items():
        low,high=zip(*pairs)
        for (p,s),agents in models.items():
            a=agents[j]
            rows.append(dict(regime=regime,light=j,phase=phase,trace=t,probe=probe,
                             period=p,seed=s,**describe(margins(a,low),margins(a,high),True)))
    export(dest/"sensitivity.csv",rows)
    prior=read_rows(BANK/"sensitivity.csv")
    for file,fields in (("probes",["period","probe"]),("agents",["period","seed","light","regime","probe"]),
                        ("pooled",["period","seed","light"])):
        combined=[]
        for method,table in (("old",prior),("cut",rows)):
            for r in paired(table,fields):
                combined.append(dict(method=method if isinstance(r["period"],(float,int)) else "timer/pressure",**r))
        export(dest/(file+".csv"),combined)


@torch.no_grad()
def main(folder):
    torch.set_num_threads(1)
    dest=Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="analysis10-"))
    print(dest,flush=True)
    plan=read(folder/"plan.json")
    done=read(folder/"complete.json")
    require(digest(folder/"plan.json")==done["plan_hash"] and
            digest(SRC/"plan.json")==plan["control"] and
            sum(done["worker_seconds"].values())<=1800,"Budget or plan")
    for name,key in (("pilot","pilot10"),("correction","correction")):
        require(digest(Path(__file__).with_name(name+".py"))==plan[key],"Driver")
    current=lookup(folder)
    prior=evidence(read(SRC/"plan.json"))
    require(set(prior)=={k for k in current if k[1]!=42},"Missing runs")
    models=training(folder,plan,current,prior,dest)
    sensitivity(models,dest)
    validation(plan,current,prior,models,dest)
    save(dest/"audit.json",dict(**done,report=digest(Path(__file__)),bank=digest(BANK/"bank.json"),
                                checkpoints={str(p.relative_to(folder)):digest(p) for p in folder.glob("*/*.pt")}))
    print("Verified",dest)


if __name__=="__main__":
    main(Path(sys.argv[1]))
