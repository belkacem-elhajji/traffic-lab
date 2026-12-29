"""Frozen tails on trajectories where both controllers follow the tested policy."""
from statistics import mean
import torch

from research.ddqn import GAMMA
from research.phase10.correction import free
from research.phase12.audit import discounted
from research.phase18.core import assess
from research.reporting.phase5 import require


@torch.inference_mode()
def endpoint(agent,raw,mode,complete):
    # With all subsequent choices greedy, C never cuts before its 240 s cap.
    require(mode in ("120","C","D"),"Window")
    lower = 120 if mode=="120" else 240
    n = 0
    for i,x in enumerate(raw):
        require(x["seconds"]>0,"Duration")
        n += x["seconds"]
        if x["successor"] is None or n>=lower:
            break
    last = raw[i]
    prefix = discounted(raw[:i+1])[1]
    pred = 0.
    if last["successor"] is None:
        require(complete and i==len(raw)-1,"False terminal")
    else:
        require(n>=lower and i+1<len(raw) and last["successor"]==raw[i+1]["state"],"Censored prefix")
        free(last["successor"])
        s = torch.tensor(last["successor"],dtype=torch.float32)
        chosen = int(agent.online(s).argmax())
        require(chosen==raw[i+1]["action"],"Endpoint action off policy")
        pred = float(agent.target(s)[chosen])
    rest = discounted(raw[i+1:])[1] if complete else None
    boot = GAMMA**n*pred
    tail = GAMMA**n*rest if complete else None
    free(raw[0]["state"])
    q = float(agent.online(torch.tensor(raw[0]["state"],dtype=torch.float32))[raw[0]["action"]])
    return dict(seconds=n,prefix=prefix,forecast=pred,realized=rest,boot=boot,tail=tail,
                backup=prefix+boot,actual=prefix+tail if complete else None,q=q)


def paired(h,s):
    require(h["unfinished"]==s["unfinished"]==0,"Incomplete pair")
    delay = s["mean_delay_s"]-h["mean_delay_s"]
    d = {k:s[k]-h[k] for k in ("prefix","backup","boot","tail","actual","q","exact120")}
    d["delay"] = delay
    d["horizon"] = (s["seconds"]+h["seconds"])/2
    for k in ("forecast","realized"):
        d[k] = (h[k]+s[k])/2
    d["endpoint_mae"] = mean(abs(x["forecast"]-x["realized"]) for x in (h,s))
    d["anchor_mae"] = mean(abs(x["q"]-x["actual"]) for x in (h,s))
    d["gap_error"] = abs(d["boot"]-d["tail"])
    d["no_boot_error"] = abs(d["tail"])
    d["anchor_gap_error"] = abs(d["q"]-d["actual"])
    d["gap_extra"] = d["gap_error"]-d["no_boot_error"]
    d["tail_sign"] = assess(-d["tail"],d["boot"])[0]
    for k in ("exact120","prefix","backup","actual","q"):
        d[k+"_ok"],d[k+"_cost"] = assess(delay,d[k])
        d[k+"_aligned"] = assess(-d["actual"],d[k])[0]
    # A tie in the measured outcome provides no preference.
    if abs(delay)>=1e-8:
        d["gain"] = d["backup_ok"]-d["prefix_ok"]
        d["cost_delta"] = d["backup_cost"]-d["prefix_cost"]
        d["fixed"] = int(d["prefix_ok"]==0 and d["backup_ok"]==1)
        d["spoiled"] = int(d["prefix_ok"]==1 and d["backup_ok"]==0)
        d["amplified"] = int(d["prefix_ok"]==d["backup_ok"]==0 and abs(d["backup"])>abs(d["prefix"]))
    else:
        d.update(gain=None,cost_delta=None,fixed=None,spoiled=None,amplified=None)
    return d
