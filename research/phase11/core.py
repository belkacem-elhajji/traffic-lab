"""Evaluate logged semi-Markov prefixes. No optimizer or simulator."""
from dataclasses import dataclass
import torch

from research.ddqn import GAMMA
from research.phase10.correction import free
from research.reporting.phase5 import require


@dataclass(frozen=True)
class Endpoint:
    seconds: int
    reward: float
    discount: float
    bootstrap: float
    disagree: bool

    @property
    def target(self):
        return self.reward + self.discount*self.bootstrap


def prefixes(raw):
    elapsed = 0
    reward = 0.
    result = []
    for i,step in enumerate(raw):
        free(step["state"])
        require(step["action"] in (0,1) and step["seconds"]>0,"Interval")
        reward += GAMMA**elapsed*step["reward"]
        elapsed += step["seconds"]
        s = step["successor"]
        if s is not None:
            free(s)
        last = elapsed>=120 or s is None
        if not last:
            require(i+1<len(raw) and raw[i+1]["state"]==s,"Broken sequence")
        result.append((elapsed,reward,s,None if last else raw[i+1]["action"]))
        if last:
            return result
    raise ValueError("Unresolved window")


@torch.no_grad()
def evaluate(agent, paths):
    states = [s for path in paths for _,_,s,_ in path if s is not None]
    if states:
        x = torch.tensor(states,dtype=torch.float32)
        q = agent.online(x)
        for i in ((q[:,1]-q[:,0]).abs()<1e-4).nonzero().flatten().tolist():
            q[i]=agent.online(x[i])
        actions = q.argmax(1)
        values = agent.target(x).gather(1,actions[:,None]).flatten()
        require(torch.isfinite(q).all() and torch.isfinite(values).all(),"Q values")
        iterator = iter(zip(actions.tolist(),values.tolist()))
    for path in paths:
        row=[]
        for t,r,s,a in path:
            greedy,v = next(iterator) if s is not None else (None,0.)
            row.append(Endpoint(t,r,GAMMA**t if s is not None else 0.,v,
                                a is not None and greedy!=a))
        yield row


def cut(path):
    return next((i for i,x in enumerate(path) if x.disagree),len(path)-1)


def mix(path, index, keep):
    """Convex mixture of full and stopped estimators. No importance ratios."""
    require(0<=keep<=1 and 0<=index<len(path),"Weights")
    a,b=path[index],path[-1]
    return tuple((1-keep)*u+keep*v for u,v in (
        (a.target,b.target),(a.reward,b.reward),(a.seconds,b.seconds),
        (a.discount,b.discount),(a.seconds>=120,b.seconds>=120),
        ((1-GAMMA**a.seconds)/(1-GAMMA),(1-GAMMA**b.seconds)/(1-GAMMA))))


def swap_pairs(paths):
    """All symmetric duration swaps at legal endpoints with distinct durations."""
    locations=[{x.seconds:i for i,x in enumerate(p)} for p in paths]
    times=[p[cut(p)].seconds for p in paths]
    for i,a in enumerate(times):
        for j in range(i):
            b=times[j]
            if a!=b and b in locations[i] and a in locations[j]:
                yield i,j,locations[i][b],locations[j][a]

