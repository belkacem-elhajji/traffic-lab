"""Offline window audit. All indices are local to one complete episode."""
import numpy as np
from research.phase10.correction import free
from research.reporting.phase5 import require


def boundaries(raw,end):
    require(bool(raw),"Empty episode")
    for i,x in enumerate(raw):
        free(x["state"])
        require(x["action"] in (0,1) and x["seconds"]>0,"Invalid decision")
        if i+1<len(raw):
            require(x["successor"]==raw[i+1]["state"] and
                    x["seconds"] in ((1,34) if not x["action"] else (33,)),"Broken interval")
        else:
            require(x["successor"] is None,"Censored episode")
    times = np.r_[30,30+np.cumsum([x["seconds"] for x in raw])]
    require(times[-1]==end,"Clearance mismatch")
    return times


def endpoints(times,minimum):
    stop = np.minimum(np.searchsorted(times,times[:-1]+minimum),len(times)-1)
    elapsed = times[stop]-times[:-1]
    terminal = stop==len(times)-1
    require(np.all((elapsed>=minimum)|terminal) and np.all(elapsed<minimum+34),"Duration")
    return stop,elapsed,terminal


def discounts(elapsed,terminal,gamma):
    return np.where(terminal,0.,gamma**elapsed)


def returns(series,start,end,gamma):
    # Backwards recurrence avoids dividing by tiny late-episode discounts.
    total = np.zeros(len(series)+1)
    for k in range(len(series)-1,-1,-1):
        total[k] = series[k]+gamma*total[k+1]
    return total[start]-gamma**(end-start)*total[end]


def inside(times,start,end,mask):
    # Exclude the initiating action and endpoint, including simultaneous actions.
    lo = np.searchsorted(times,start,side="right")
    hi = np.searchsorted(times,end,side="left")
    c = np.r_[0,np.cumsum(mask)]
    return c[hi]-c[lo]
