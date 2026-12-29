"""Rank recorded prefixes separately from through-clearance hindsight."""
from pathlib import Path
import tempfile
import sys
import time
import numpy as np
from research.baseline import digest
from research.evaluate import save
from research.phase9.report import read_rows,grouped
from research.phase13.replay import RUN
from research.phase21.core import choose,metric,folds,winner,bootstrap
from research.phase21.score import AUDIT
from research.reporting.phase5 import require,read,export

BASE = ("queue",.995,"legal",120)
KEY = ["trace","regime","light","phase","t","arm","seed"]
CONFIG = ("cost","gamma","window","seconds")


def panel():
    x = [r for r in read_rows(AUDIT/"branches.csv") if r["mode"]==120 and r["arm"]!="17uniform"]
    good,bad = [],[]
    for label,g in grouped(x,KEY):
        h,s = sorted(g,key=lambda r:r["action"])
        require(h["action"]==0 and s["action"]==1,"Pair")
        label.update(hold=h["folder"],switch=s["folder"])
        if h["unfinished"] or s["unfinished"]:
            bad.append(dict(**label,uh=h["unfinished"],us=s["unfinished"]))
        else:
            good.append(dict(**label,delay=s["mean_delay_s"]-h["mean_delay_s"]))
    require((len(good),len(bad))==(1552,48),"Panel")
    return good,bad


def main(src):
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=RUN,prefix="analysis21-"))
    print(dest,flush=True)
    done = read(src/"complete.json")
    require(digest(src/"scores.csv")==done["scores"] and digest(src/"design.json")==done["design"],"Source")
    good,bad = panel()
    table = {}
    for r in read_rows(src/"scores.csv"):
        key = tuple(r[k] for k in CONFIG)
        table.setdefault(key,{})[r["folder"]] = (r["value"],r["elapsed"])
    keys = sorted(table,key=lambda k:(k[2],k[3],k[0],k[1]))
    require(len(keys)==(156 if read(src/"design.json").get("exploratory") else 108),"Grid")
    base = keys.index(BASE)
    labels = [dict(zip(CONFIG,k)) for k in keys]
    def arrays(rows,ks):
        return [np.array([[table[k][r[a]] for k in ks] for r in rows]) for a in ("hold","switch")]
    h,s = arrays(good,keys)
    gaps = s[:,:,0]-h[:,:,0]
    duration = s[:,:,1]-h[:,:,1]
    pref = choose(gaps)
    delay = np.array([x["delay"] for x in good])[:,None]
    acc,risk = metric(delay,pref)
    allrows = np.ones(len(good),dtype=bool)
    ids = {w:[i for i,k in enumerate(keys) if k[2]==w] for w in ("fixed","legal","full")}
    best = {w:winner(risk,ix,allrows) for w,ix in ids.items()}
    blocks = list(folds([r["trace"] for r in good]))
    cv,selected = [],{}
    for w in ("fixed","legal"):
        predicted = np.zeros(len(good))
        for fold,train,test in blocks:
            i = winner(risk,ids[w],train)
            predicted[test] = pref[test,i]
            cv.append(dict(fold=fold,**labels[i],train_risk=risk[train,i].mean(),n=test.sum(),
                           held_risk=risk[test,i].mean(),held_acc=acc[test,i].mean()))
        selected[w] = predicted
    export(dest/"folds.csv",cv)
    out,detail,checks = [],[],[]
    all_values = np.column_stack((risk,acc))
    ci = bootstrap(good,all_values)
    for i,k in enumerate(keys):
        other = keys.index((k[0],k[1],"fixed",k[3])) if k[2]=="legal" else i
        for field in ("all","arm","regime","seed","light","phase"):
            for val in (["all"] if field=="all" else sorted({r[field] for r in good})):
                mask = allrows if field=="all" else np.array([r[field]==val for r in good])
                d = dict(**labels[i],group=field,level=val,n=mask.sum(),
                         accuracy=acc[mask,i].mean(),regret=risk[mask,i].mean(),
                         switch=pref[mask,i].mean(),ties=(pref[mask,i]==.5).sum(),
                         mean_s=((s[mask,i,1]+h[mask,i,1])/2).mean(),
                         unequal=(duration[mask,i]!=0).mean(),
                         shorter=np.mean((duration[mask,i]*gaps[mask,i]<0)[duration[mask,i]!=0])
                            if np.any(duration[mask,i]) else None,
                         flip_vs_fixed=(pref[mask,i]!=pref[mask,other]).mean() if k[2]=="legal" else None,
                         delta_vs_fixed=(risk[mask,i]-risk[mask,other]).mean() if k[2]=="legal" else None)
                if field=="all":
                    for name,v in (("regret",ci[:,i]),("accuracy",ci[:,i+len(keys)]),
                                   ("vs_base",ci[:,i]-ci[:,base]),("vs_fixed",ci[:,i]-ci[:,other])):
                        d[name+"_lo"],d[name+"_hi"] = np.percentile(v,[2.5,97.5])
                    out.append(d)
                else:
                    detail.append(d)
    export(dest/"ranking.csv",sorted(out,key=lambda r:r["regret"]))
    export(dest/"strata.csv",detail)
    # Inspect the one-sided failures separately, without inventing final delay.
    one = [r for r in bad if not r["uh"] or not r["us"]]
    short = ids["fixed"]+ids["legal"]
    bh,bs = arrays(one,[keys[i] for i in short])
    picked = choose(bs[:,:,0]-bh[:,:,0])
    for j,i in enumerate(short):
        checks.append(dict(**labels[i],one_failed=len(one),both_failed=len(bad)-len(one),
                           clears=sum(v if r["uh"] else 1-v for r,v in zip(one,picked[:,j]))))
    export(dest/"failures.csv",bad)
    export(dest/"clearance.csv",checks)
    controls = {(r["trace"],r["light"],r["phase"],r["arm"],r["seed"]):r
                for r in read_rows(RUN/"analysis20-i9zecj7q"/"pairs.csv") if r["mode"]==120}
    old = [controls[tuple(r[k] for k in ("trace","light","phase","arm","seed"))] for r in good]
    require(np.allclose([r["prefix"] for r in old],gaps[:,base],atol=1e-6),"Base")
    comparison = []
    for name,p in [("baseline",pref[:,base]),*[(w+"_selected",p) for w,p in selected.items()],
                   *[(w+"_best",pref[:,i]) for w,i in best.items()]]:
        a,b = metric(delay[:,0],p)
        change = b-risk[:,base]
        low,high = np.percentile(bootstrap(good,change[:,None]),[2.5,97.5])
        comparison.append(dict(method=name,accuracy=a.mean(),regret=b.mean(),
                               delta=change.mean(),low=low,high=high))
    for name in ("fixed30","fixed42","actuated","pressure","q","backup"):
        comparison.append(dict(method=name,accuracy=np.mean([r[name+"_ok"] for r in old]),
                               regret=np.mean([r[name+"_cost"] for r in old]),delta=None,low=None,high=None))
    export(dest/"references.csv",comparison)
    for j,r in enumerate(good):
        for name,i in dict(base=base,**best).items():
            r[name+"_gap"] = gaps[j,i]
            r[name+"_regret"] = risk[j,i]
        for name,p in selected.items():
            r[name+"_heldout_switch"] = p[j]
    export(dest/"decisions.csv",good)
    save(dest/"audit.json",dict(seconds=time.monotonic()-start,source=done,code=digest(Path(__file__)),
        core=digest(Path(__file__).with_name("core.py")),best={k:labels[v] for k,v in best.items()}))


if __name__=="__main__":
    main(Path(sys.argv[1]))
