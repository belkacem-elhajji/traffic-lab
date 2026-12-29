"""Frozen legal-endpoint values in original gamma=.995 units."""
import torch
from research.ddqn import GAMMA
from research.phase10.correction import free
from research.phase12.audit import discounted
from research.reporting.phase5 import require


def boundary(raw, mode, greedy):
    require(mode in ("120","C","D"),"Window")
    elapsed = 0
    for i,x in enumerate(raw):
        require(x["seconds"]>0,"Duration")
        elapsed += x["seconds"]
        if x["successor"] is None:
            require(i+1==len(raw),"Crossed terminal")
            return i+1,elapsed
        if elapsed>=120:
            require(i+1<len(raw) and x["successor"]==raw[i+1]["state"],"Missing endpoint")
            if mode=="120" or elapsed>=240 or (mode=="C" and greedy[i+1]!=raw[i+1]["action"]):
                return i+1,elapsed
    raise ValueError("Censored prefix")


@torch.inference_mode()
def predict(a, raw, mode, complete):
    # Reach at least the 240 s cap and its next free decision.
    head = raw[:241]
    for x in head:
        free(x["state"])
    inp = torch.tensor([x["state"] for x in head],dtype=torch.float32)
    online = a.online(inp)
    greedy = online.argmax(1).tolist()
    k,n = boundary(raw,mode,greedy)
    terminal = raw[k-1]["successor"] is None
    require(not terminal or complete,"Truncation isn't terminal")
    prefix = discounted(raw[:k])[1]
    pred = behavior = 0.
    match = None
    if not terminal:
        vals = a.target(inp[k])
        chosen = raw[k]["action"]
        pred,behavior = float(vals[greedy[k]]),float(vals[chosen])
        match = int(greedy[k]==chosen)
    discount = GAMMA**n
    rest = discounted(raw[k:])[1] if complete else None
    return dict(seconds=n,prefix=prefix,forecast=pred,realized=rest,match=match,
                boot=discount*pred,tail=discount*rest if complete else None,
                backup=prefix+discount*pred,behavior=prefix+discount*behavior,
                actual=prefix+discount*rest if complete else None,
                q=float(online[0,raw[0]["action"]]))


def comparison(h,s,delay):
    d = {k:s[k]-h[k] for k in ("prefix","backup","behavior","boot","q")}
    d["both_match"] = int(h["match"]==s["match"]==1)
    if delay is None:
        return d
    for k in ("tail","actual"):
        d[k] = s[k]-h[k]
    require(abs(delay)>1e-8 and abs(d["actual"])>1e-8,"Outcome tie")
    for k in ("prefix","backup","actual","behavior","q"):
        right = (d[k]>0)==(delay<0)
        d[k+"_ok"] = int(right)
        d[k+"_cost"] = 0. if right else abs(delay)
        d[k+"_aligned"] = int((d[k]>0)==(d["actual"]>0))
    d["fixed"] = int(d["backup_ok"] and not d["prefix_ok"])
    d["spoiled"] = int(d["prefix_ok"] and not d["backup_ok"])
    d["amplified"] = int(not d["prefix_ok"] and not d["backup_ok"] and
                         abs(d["backup"])>abs(d["prefix"]))
    d["gain"] = d["backup_ok"]-d["prefix_ok"]
    d["cost_delta"] = d["backup_cost"]-d["prefix_cost"]
    d["gap_error"] = abs(d["boot"]-d["tail"])
    d["no_boot_error"] = abs(d["tail"])
    return d
