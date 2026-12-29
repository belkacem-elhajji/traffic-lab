"""Matched decisions and whole-trace resampling."""
import numpy as np
from research.reporting.phase5 import require


def choose(gap):
    return np.where(np.abs(gap)<1e-8,.5,(gap>0).astype(float))


def metric(delay,p):
    # Positive delay means SWITCH was worse. Half credit on tied preferences.
    d = np.asarray(delay)
    require(np.all(np.abs(d)>1e-8),"Tied outcome")
    correct = np.where(d<0,p,1-p)
    return correct,(1-correct)*np.abs(d)


def folds(trace):
    # 1001,1002 are replicate 0, 1004,1005 are replicate 1, etc.
    x = (np.asarray(trace,dtype=int)-1000)//3
    require(set(x)==set(range(10)),"Replicate coverage")
    for i in range(10):
        yield i,x!=i,x==i


def winner(risk,ids,mask):
    return min(ids,key=lambda i:(risk[mask,i].mean(),i))


def bootstrap(rows,values,draws=5000):
    # Average within the sampled panel, preserving multiplicity of completed pairs.
    rng = np.random.default_rng(2101)
    seeds = sorted({r["seed"] for r in rows})
    groups = sorted({(r["regime"],r["trace"]) for r in rows})
    sums = np.zeros((len(seeds),len(groups),values.shape[1]))
    counts = np.zeros(sums.shape[:2])
    for r,v in zip(rows,values,strict=True):
        k = seeds.index(r["seed"]),groups.index((r["regime"],r["trace"]))
        sums[k] += v
        counts[k] += 1
    sw = rng.multinomial(len(seeds),[1/len(seeds)]*len(seeds),draws)
    tw = np.zeros((draws,len(groups)))
    for regime in sorted({k for k,_ in groups}):
        ix = [i for i,(k,_) in enumerate(groups) if k==regime]
        tw[:,ix] = rng.multinomial(len(ix),[1/len(ix)]*len(ix),draws)
    w = (sw[:,:,None]*tw[:,None,:]).reshape(draws,-1)
    denom = w@counts.flatten()
    require(denom.min()>0,"Empty resample")
    return (w@sums.reshape(w.shape[1],-1))/denom[:,None]
