"""Frozen continuation report. One vote per (checkpoint seed, traffic anchor)."""
import csv
from pathlib import Path
from statistics import mean
import sys
import tempfile
import numpy as np

from research.baseline import digest
from research.evaluate import save
from research.phase9.report import read_rows,grouped
from research.phase13.replay import RUN,SEEDS
from research.phase18.core import assess
from research.phase19.audit import TRAIN,SRC
from research.phase16.core import controls as rules
from research.phase20.core import paired
from research.reporting.phase5 import export,read,require,METRICS

OLD = RUN/"phase19-xz2jhy6l"
KEY = ("trace","light","phase","arm","seed","mode")
MEASURE = ("horizon","forecast","realized","endpoint_mae","anchor_mae","gap_error","no_boot_error",
           "gap_extra","anchor_gap_error","tail_sign","prefix_aligned","backup_aligned","q_aligned",
           "exact120_ok","prefix_ok","backup_ok","actual_ok","q_ok","gain","exact120_cost","prefix_cost",
           "backup_cost","actual_cost","q_cost","cost_delta","pressure_ok","actuated_ok","fixed30_ok",
           "fixed42_ok","pressure_cost","actuated_cost","fixed30_cost","fixed42_cost","q_switch",
           "prefix_switch","backup_switch","optimal_switch")
MATCH = ("old_endpoint_mae","endpoint_mae","endpoint_change","old_gap_error","gap_error","gap_change",
         "old_no_boot_error","no_boot_error","old_anchor_mae","anchor_mae","anchor_change",
         "old_anchor_gap_error","anchor_gap_error","old_backup_ok","backup_ok","old_prefix_ok","prefix_ok",
         "old_q_ok","q_ok","old_actual_ok","actual_ok","delay_reversal","reward_reversal")


def crossed(rows,fields,draws=5000):
    # Reweight incomplete grids without treating repeated seeds as independent traces.
    clusters = sorted({(x["regime"],x["trace"]) for x in rows})
    rng = np.random.default_rng(2020)
    tw = np.zeros((draws,len(clusters)))
    for regime in sorted({k for k,_ in clusters}):
        ix = [i for i,(k,_) in enumerate(clusters) if k==regime]
        tw[:,ix] = rng.multinomial(len(ix),[1/len(ix)]*len(ix),size=draws)
    sw = rng.multinomial(5,[.2]*5,size=draws)
    for field in fields:
        sums = np.zeros((len(SEEDS),len(clusters)))
        n = np.zeros_like(sums)
        for x in rows:
            if x[field] is not None:
                key = SEEDS.index(x["seed"]),clusters.index((x["regime"],x["trace"]))
                sums[key] += x[field]
                n[key] += 1
        if not n.sum():
            continue
        num,den = (np.einsum("ij,jk,ik->i",sw,v,tw) for v in (sums,n))
        samples = num[den>0]/den[den>0]
        lo,hi = np.percentile(samples,[2.5,97.5])
        yield dict(metric=field,n=int(n.sum()),mean=sums.sum()/n.sum(),low=lo,high=hi,draws=len(samples))


def key(x):
    return tuple(x[k] for k in KEY)


def references(own):
    # Phase 19 used batched float32 inference. Use identical scalar values for both outcomes.
    direct = {(key(x),x["action"]):x["q"] for x in own}
    meta = read(OLD/"audit.json")
    require(digest(OLD/"pairs.csv")==meta["pairs"] and
            all(digest(v/"snapshots.csv")==meta["checkpoints"][k] for k,v in TRAIN.items()),"Prior models")
    branches = {(key(x),x["action"]):x for x in read_rows(OLD/"branches.csv")}
    require(branches.keys()==direct.keys(),"Different model grids")
    max_delta = max(abs(x["q"]-direct[k]) for k,x in branches.items())
    print("Largest scalar/batch difference",max_delta)
    require(max_delta<0.0005,"Initial action values changed")
    for k,x in branches.items():
        x["q"] = direct[k]
    refs = {}
    for r in read_rows(OLD/"pairs.csv"):
        k = key(r)
        gap = branches[k,1]["q"]-branches[k,0]["q"]
        require((gap>0)==(r["q"]>0),"Changed greedy action")
        r["q"] = gap
        r["endpoint_mae"] = mean(abs(branches[k,a]["forecast"]-branches[k,a]["realized"]) for a in (0,1))
        r["anchor_mae"] = mean(abs(branches[k,a]["q"]-branches[k,a]["actual"]) for a in (0,1))
        r["anchor_gap_error"] = abs(r["q"]-r["actual"])
        refs[k] = r
    return refs


def compare(r,ref):
    require(abs(r["q"]-ref["q"])<1e-5,"Changed initial Q")
    out = dict(r)
    for k in MATCH:
        if k.startswith("old_"):
            out[k] = ref[k[4:]]
    for k in ("endpoint","anchor"):
        out[k+"_change"] = r[k+"_mae"]-ref[k+"_mae"]
    out["gap_change"] = r["gap_error"]-ref["gap_error"]
    for k,v in (("delay","delay"),("reward","actual")):
        out[k+"_reversal"] = int(r[v]*ref[v]<0)
    return out


def summarize(rows,fields,matched):
    for group in ("all","seed","regime","light","phase","simultaneous"):
        for z,g in grouped(rows,[] if group=="all" else [group]):
            d = dict(group=group,level=z.get(group,"all"),n=len(g),traces=len({x["trace"] for x in g}))
            if not matched:
                for k in ("fixed","spoiled","amplified"):
                    d[k] = sum(x[k] or 0 for x in g)
                d["ties"] = sum(x["gain"] is None for x in g)
            for k in fields:
                v = [x[k] for x in g if x[k] is not None]
                d[k] = mean(v) if v else None
            yield d


def main(src):
    dest = Path(tempfile.mkdtemp(dir=RUN,prefix="analysis20-"))
    print(dest,flush=True)
    require(digest(src/"branches.csv")==read(src/"audit.json")["branches"],"Audit")
    branches = read_rows(src/"branches.csv")
    refs = references(branches)
    controls = {(r["trace"],r["light"],r["phase"]):rules(r["light"],r["state"])
                for block in read(SRC/"results.json") for r in block["pairs"]}
    simultaneous = set()
    for block in read(SRC/"results.json"):
        with (SRC/block["base"]/"signals.csv").open(newline="") as fp:
            free = {(int(r["t"]),r["light"]) for r in csv.DictReader(fp) if r["legal"]=="hold|switch"}
        for r in block["pairs"]:
            other = "J2" if r["light"]=="J1" else "J1"
            if (r["t"],other) in free:
                simultaneous.add((r["trace"],r["light"],r["phase"]))
    pairs,matched,failures,service,summaries,results,intervals = [],[],[],[],[],[],[]
    for label,group in grouped(branches,KEY):
        h,s = sorted(group,key=lambda x:x["action"])
        require((h["action"],s["action"])==(0,1),"Action pair")
        label.update(t=h["t"],regime=h["regime"],hold=h["folder"],switch=s["folder"])
        label["simultaneous"] = int((h["trace"],h["light"],h["phase"]) in simultaneous)
        if h["unfinished"] or s["unfinished"]:
            f = dict(**label,hold_unfinished=h["unfinished"],switch_unfinished=s["unfinished"])
            for name in ("q","prefix","backup"):
                f[name] = s[name]-h[name]
                f[name+"_clears"] = int((s if f[name]>0 else h)["unfinished"]==0)
            failures.append(f)
            continue
        r = dict(**label,**paired(h,s))
        r["optimal_switch"] = int(r["delay"]<0)
        for k in ("q","prefix","backup"):
            r[k+"_switch"] = int(r[k]>0)
        ctrl = controls[h["trace"],h["light"],h["phase"]]
        require(ctrl[0]==h["pressure"],"Reference action")
        for k,choice in (("fixed30",1),("fixed42",-1),("pressure",2*h["pressure"]-1),
                         ("actuated",2*ctrl[1]-1)):
            r[k+"_ok"],r[k+"_cost"] = assess(r["delay"],choice)
        pairs.append(r)
        if key(r) in refs:
            matched.append(compare(r,refs[key(r)]))
    require(len(pairs)+len(failures)==2800,"Panel")
    for tag,data,fields,metrics,out in (
        ("own",pairs,MEASURE,("gap_extra","gain","cost_delta","backup_ok","q_ok","actual_ok"),summaries),
        ("matched",matched,MATCH,("gap_change","endpoint_change","anchor_change","delay_reversal"),results)):
        for label,g in grouped(data,["arm","mode"]):
            out.extend(dict(**label,**x) for x in summarize(g,fields,tag=="matched"))
            intervals.extend(dict(panel=tag,**label,**x) for x in crossed(g,metrics))
    for label,g in grouped([x for x in branches if x["mode"]==120],["arm","regime","action"]):
        s = dict(**label,n=len(g),failed=sum(x["unfinished"]>0 for x in g))
        for field in (*METRICS,"mean_green_s","at_cap_pct","teleports","collision_samples"):
            vals = [x[field] for x in g]
            s[field] = None if None in vals else mean(vals)
        service.append(s)
    for name,data in (("pairs",pairs),("failed",failures),("service",service),("summary",summaries),
                      ("matched",matched),("comparison",results),("intervals",intervals)):
        if data:
            export(dest/(name+".csv"),data)
    save(dest/"audit.json",dict(code=digest(Path(__file__)),audit=digest(src/"audit.json"),
         prior=digest(OLD/"audit.json"),pairs=len(pairs),matched=len(matched),failures=len(failures)))


if __name__=="__main__":
    main(Path(sys.argv[1]))
