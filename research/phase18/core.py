"""Offline comparisons. Positive score differences favor switching."""
from collections import Counter
import csv
import xml.etree.ElementTree as ET
import numpy as np

from research.phase9.exploration import costs
from research.reporting.phase5 import require


def streams(path, route):
    due = Counter(int(float(x.get("depart"))) for x in ET.parse(path/route).findall("vehicle"))
    done = Counter(int(float(x.get("arrival"))) for x in ET.parse(path/"trips.xml").findall("tripinfo"))
    current = np.array(costs(path,route))
    with (path/"queues.csv").open(newline="") as fp:
        stopped = -np.array([sum(map(int,row[1:])) for row in list(csv.reader(fp))[1:]])/100
    # Charge all due vehicles still unfinished at each step's end, including pending.
    outstanding = np.cumsum([due[i]-done[i+1] for i in range(len(current))])
    require(outstanding.min()>=0 and outstanding[-1]==0 and
            np.all(current<=stopped+1e-10),"Cost ledger")
    return dict(queue=current,stopped=stopped,outstanding=-outstanding/100)


def scores(series, t):
    result = {}
    for key,values in series.items():
        tail = np.asarray(values[t:],dtype=float)
        for rate in (.995,.999,1.):
            sums = np.cumsum(tail*rate**np.arange(len(tail)))
            for n in (120,240,"full"):
                idx = len(tail) if n=="full" else min(n,len(tail))
                result[f"{key}_{rate}_{n}"] = sums[idx-1]
    return result


def assess(delay, reward):
    # delay is switch minus hold. Split tied preferences evenly in expectation.
    if abs(delay)<1e-8:
        return None,0.
    credit = .5 if abs(reward)<1e-8 else float(delay*reward<0)
    return credit,(1-credit)*abs(delay)


def resample(rows, draws=5000):
    rng = np.random.default_rng(1801)
    ids = sorted({(x["regime"],x["trace"]) for x in rows})
    counts = np.zeros((draws,len(ids)))
    for regime in sorted({k for k,_ in ids}):
        ix = [i for i,(k,_) in enumerate(ids) if k==regime]
        counts[:,ix] = rng.multinomial(len(ix),[1/len(ix)]*len(ix),size=draws)
    weights = counts[:,[ids.index((x["regime"],x["trace"])) for x in rows]]
    return weights/weights.sum(axis=1,keepdims=True)

