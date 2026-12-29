"""Matched replay format. Store observed rewards only, never learned values."""
import numpy as np
from research.phase10.correction import free
from research.reporting.phase5 import require

CONFIG = {
    "original":("queue",.995,120),
    "duration":("queue",.995,1800),
    "reward":("outstanding",.995,1800),
    "discounted":("outstanding",.9995,1800),
    "undiscounted":("outstanding",1.,1800),
}


def encode_branch(raw,series,complete):
    require(len(raw)>0 and all(x["seconds"]>0 for x in raw),"Empty or invalid trajectory")
    require((raw[-1]["successor"] is None)==complete,"Timeout/terminal")
    for x in raw:
        free(x["state"])
    for x,y in zip(raw,raw[1:]):
        require(x["successor"]==y["state"],"Crossed episode boundary")
    times = np.cumsum([x["seconds"] for x in raw])
    length = len(series["queue"])
    require(all(len(s)==length for s in series.values()),"Reward timeline")
    require(times[-1]==length if complete else times[-1]<length,"End time")
    starts = np.r_[0,times[:-1]]
    reward = series["queue"]
    for k,x in enumerate(raw):
        values = reward[starts[k]:times[k]]
        require(abs(float(values@(.995**np.arange(len(values))))-x["reward"])<1e-7,"Recorded cost")
    windows = {}
    for key,(cost,gamma,n) in CONFIG.items():
        if not complete and times[-1]<n:
            continue
        i = min(len(times)-1,int(np.searchsorted(times,n)))
        elapsed = int(times[i])
        state = raw[i]["successor"]
        if state is not None:
            free(state)
        require((elapsed>=n or state is None) and elapsed<n+34,"Free endpoint")
        values = series[cost]
        prefix = float(values[:elapsed]@(gamma**np.arange(elapsed)))
        windows[key] = dict(seconds=elapsed,reward=prefix,terminal=state is None,
            bootstrap=0. if state is None else gamma**elapsed,next_state=state,
            intermediate=i)
    return windows


def validate_pair(pair):
    free(pair["state"])
    require([b["action"] for b in pair["branches"]]==[0,1],"Paired ordering")
    for b in pair["branches"]:
        require(not b["unfinished"] and set(b["windows"])==set(CONFIG),"Incomplete pair")
        for key,z in b["windows"].items():
            _,gamma,n = CONFIG[key]
            require(z["seconds"]>0 and z["seconds"]<n+34 and np.isfinite(z["reward"])
                    and z["reward"]<=0,"Invalid return")
            if z["terminal"]:
                require(z["next_state"] is None and z["bootstrap"]==0,"Terminal")
            else:
                free(z["next_state"])
                require(z["seconds"]>=n and abs(z["bootstrap"]-gamma**z["seconds"])<1e-10,"Discount")


def transfer(a,choices):
    # The controller uses one float32 input at a time. Preserve its exact
    # reduction order and argmax tie behavior when verifying frozen actions.
    return sum(a.choose(state)!=act for _,state,act in choices)
