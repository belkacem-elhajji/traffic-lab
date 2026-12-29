"""Frozen Phase 8 diagnostics. No demand generation or optimization."""
from collections import defaultdict
import csv
from pathlib import Path
import random
import tempfile
import time

import torch

from research.baseline import ROOT, INPUT, NET, digest
from research.ddqn import Agent, encode
from research.evaluate import save
from research.reporting.phase5 import export, read, require
from research.signals import Signal, Request, validate_network, policy
from research.train import weights

SRC = ROOT/"runs/phase8-mj18vhrc"
PRE = ROOT/"runs/phase6-w2kt_cl7"
GROUPS = validate_network(INPUT/NET)
LINK = {"J1":"E1_0", "J2":"-E1_0"}


def agents(period, seed, episode, plan):
    base = PRE if episode == 15 else SRC/str(period)
    path = base/f"seed-{seed}-ep-{episode}.pt"
    if episode == 15:
        require(digest(path) == plan["warm_hash"][str(seed)], "Prefix")
    data = torch.load(path, weights_only=True, map_location="cpu")
    checksum = plan["source_hash"] if episode == 15 else digest(SRC/"plan.json")
    require((data["seed"], data["episode"], data["plan_hash"]) == (seed, episode, checksum), "Checkpoint")
    result = {}
    for j in LINK:
        a = Agent(0)
        a.online.load_state_dict(data[j]["online"], strict=True)
        a.online.eval().requires_grad_(False)
        result[j] = a
    return result, data


def decode(j, s):
    phase, age = (0 if s[12] else 2), round(s[14]*30)+30
    c = Signal(phase, age)
    require(c.legal() == ("hold","switch"), "Not a free decision")
    lanes = [k for p in (0,2) for k in sorted(GROUPS[j,p])]
    q = {d:0 for k in GROUPS for dest in GROUPS[k].values() for d in dest}
    q[LINK[j]] = round(s[2]*120)
    counts = {}
    for i, lane in enumerate(lanes):
        q[lane], counts[lane] = round(s[i*3]*40), round(s[i*3+1]*40)
        require(0 <= q[lane] <= counts[lane] <= (38 if lane in LINK.values() else 26), "Lane limits")
    require(0 <= q[LINK[j]] <= 38, "Connecting road")
    require(all(abs(a-b)<1e-8 for a,b in zip(s,encode(j,c,GROUPS,q,counts))), "Unsupported exit pattern")
    return c, lanes, q, counts


def quantile(values, p):
    x = sorted(values)
    return x[round((len(x)-1)*p)]


def variants(j, s, support, downstream):
    c, lanes, q, n = decode(j,s)
    green = [k for k in GROUPS[j,c.phase] if k not in LINK.values()]
    red = [k for k in GROUPS[j,2-c.phase] if k not in LINK.values()]
    def state(changes, cars=None):
        return encode(j,c,GROUPS,{**q,**changes},{**n,**(cars or {})})
    # One within-count change per color. Require observed lane-specific support.
    for name, options in (("red_queue",red),("green_queue",green)):
        for k in sorted(options):
            vals = sorted(support[k,n[k]])
            if len(vals) >= 2 and vals[-1]-vals[0] >= 3:
                yield name, state({k:vals[0]}), state({k:vals[-1]})
                break
    # Exchange actual queue/count bundles between equal-length external lanes.
    for g in sorted(green):
        for r in sorted(red):
            if (abs(q[g]-q[r]) >= 3 and q[g] in support[r,n[g]] and q[r] in support[g,n[r]]
                    and (q[g]-q[r])*(n[g]-n[r]) > 0):
                swap = state({g:q[r],r:q[g]}, {g:n[r],r:n[g]})
                yield "direction", *((s,swap) if q[g] > q[r] else (swap,s))
                break
        else:
            continue
        break
    # Transfer three moving cars from green to red without altering any halted count.
    for g in sorted(green):
        for r in sorted(red):
            if q[g] in support[g,n[g]-3] and q[r] in support[r,n[r]+3]:
                yield "moving", s, state({}, {g:n[g]-3,r:n[r]+3})
                break
        else:
            continue
        break
    lo, hi = downstream
    if hi-lo >= 3:
        yield "downstream", state({LINK[j]:lo}), state({LINK[j]:hi})


def pressure(j, s):
    clock, _, q, counts = decode(j,s)
    return int(policy("pressure", clock, j, GROUPS, q, counts)==Request.SWITCH)


def margins(a, states):
    x = torch.tensor(states, dtype=torch.float32)
    y = a.online(x)
    gap = y[:,1]-y[:,0]
    for i in (gap.abs() < .0001).nonzero().flatten().tolist():
        v = a.online(x[i])
        gap[i] = v[1]-v[0]
    require(torch.isfinite(gap).all(), "Nonfinite Q")
    return gap.double()


def describe(left, right, learned):
    a,b = left>0, right>0
    return dict(n=len(left), low_switch=int(a.sum()), high_switch=int(b.sum()),
                flips=int((a!=b).sum()), to_switch=int((~a & b).sum()),
                to_hold=int((a & ~b).sum()),
                mean_margin=float(left.mean()) if learned else None,
                mean_abs_margin=float(left.abs().mean()) if learned else None,
                margin_change=float((right-left).mean()) if learned else None,
                abs_change=float((right-left).abs().mean()) if learned else None)


def evidence(plan):
    require(digest(SRC/"plan.json")==read(SRC/"complete.json")["plan_hash"], "Plan")
    require(digest(INPUT/NET)==plan["inputs"][NET], "Network")
    for p, sha in plan["code"].items():
        require(digest(ROOT/"research"/p)==sha, p)
    require(digest(ROOT/"research/phase8/pilot.py")==plan["multi_code"], "Training driver")
    require(digest(ROOT/"research/phase6/pilot.py")==plan["driver"], "Exploration driver")
    lookup = {}
    for m in sorted(SRC.glob("*/manifest.json")):
        r = read(m)
        if r["seed"] == 42:
            continue
        require(r["status"]=="ok" and r["code"]==plan["code"], "Run mismatch")
        lookup[r["policy"],r["seed"]] = (r,m.parent)
    require(len(lookup)==270, "Incomplete campaign")
    return lookup


@torch.inference_mode()
def run():
    torch.set_num_threads(1)
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase9-"))
    print(dest,flush=True)
    plan = read(SRC/"plan.json")
    lookup = evidence(plan)
    rng = random.Random(901)
    bank, observed, models = defaultdict(list), [], {}
    for period in plan["periods"]:
        for seed in plan["seeds"]:
            models[period,seed], _ = agents(period,seed,30,plan)
            for case in plan["cases"][30:]:
                r,path = lookup[f"validation-{period}-{seed}",case["seed"]]
                require(2000<=case["demand"]<=2011, "Validation only")
                for j,a in models[period,seed].items():
                    require(weights(a)==r["adapter"][j]["before"]==r["adapter"][j]["after"], "Weight drift")
                    data = read(path/(j+"-intervals.json"))
                    x = [tuple(d["state"]) for d in data]
                    gap = margins(a,x)
                    require((gap>0).tolist() == [bool(d["action"]) for d in data], "Action drift")
                    groups = defaultdict(list)
                    for i,s in enumerate(x):
                        c,_,q,n = decode(j,s)
                        groups[c.phase,c.age].append(i)
                    for (phase,age),idx in groups.items():
                        key = case["regime"],j,phase
                        bank[key].append((case["demand"],period,seed,x[rng.choice(idx)]))
                        observed.append(dict(period=period,seed=seed,regime=key[0],trace=case["demand"],
                                             light=j,phase=phase,age=age,n=len(idx),
                                             switches=int((gap[idx]>0).sum()),margin=float(gap[idx].mean()),
                                             abs_margin=float(gap[idx].abs().mean())))
    results, examples = [], []
    for (regime,j,phase),rows in sorted(bank.items()):
        support = defaultdict(set)
        link = []
        for *_, s in rows:
            c,lanes,q,n = decode(j,s)
            for k in lanes:
                support[k,n[k]].add(q[k])
            link.append(q[LINK[j]])
        bounds = [quantile(link,p) for p in (.1,.9)]
        tests = defaultdict(list)
        for trace,p0,s0,s in rows:
            pairs = [("real",s,s), *variants(j,s,support,bounds)]
            for name,low,high in pairs:
                require(low[12:]==high[12:], "Clock changed")
                tests[name,trace].append((low,high))
                examples.append([regime,j,phase,trace,p0,s0,name,low,high])
        for (name,trace),pairs in tests.items():
            low,high = zip(*pairs)
            for p,seed in [("minimum",0),("fixed42",0),("pressure",0),*models]:
                if p=="pressure":
                    fn = lambda x: torch.tensor([pressure(j,s) for s in x],dtype=torch.float64)
                elif p in ("minimum","fixed42"):
                    fn = lambda x: torch.tensor([int(p=="minimum" or s[14]>=.4) for s in x],dtype=torch.float64)
                else:
                    fn = lambda x: margins(models[p,seed][j],x)
                results.append(dict(regime=regime,light=j,phase=phase,trace=trace,probe=name,
                                    period=p,seed=seed,**describe(fn(low),fn(high),bool(seed))))
    export(dest/"observed.csv",observed)
    export(dest/"sensitivity.csv",results)
    save(dest/"bank.json",examples)
    save(dest/"sensitivity.json",dict(seconds=time.monotonic()-start,source=digest(SRC/"plan.json"),
                                     code=digest(Path(__file__)),rows=len(examples),rng=901))
    print(len(observed),len(results),len(examples))


if __name__=="__main__":
    run()
