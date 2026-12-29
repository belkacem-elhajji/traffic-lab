"""Elapsed-time guard for a greedy trace cut. Only free decisions are stored."""
from collections import Counter

import torch

from research.ddqn import targets
from research.phase10.correction import Trace
from research.reporting.phase5 import require


def eligible_start(start,length,elapsed,floor):
    """First cumulative prefix reaching the floor, clipped to a true terminal."""
    end=start+length-1
    if not floor:
        return start
    require(floor==120,"Unsupported floor")
    offsets=torch.arange(floor)
    pos=start[:,None]+offsets
    short=(pos<=end[:,None]) & (elapsed[pos.clamp_max(len(elapsed)-1)]<floor)
    return torch.minimum(start+short.sum(1),end)


class MeasuredTrace(Trace):
    def __init__(self,agent,floor):
        super().__init__(agent)
        self.floor=floor
        self.exposure=Counter()

    def prepare(self):
        start,length,_,elapsed,terminal,*_=self.tables
        self.lower=eligible_start(start,length,elapsed,self.floor)
        require(bool(((elapsed[self.lower]>=self.floor)|terminal[self.lower]).all()),
                "Unresolved short prefix")

    @torch.no_grad()
    def backup(self,batch):
        start,length,reward,elapsed,terminal,action,following,warm=self.tables
        ix=torch.tensor([self.index[id(x)] for x in batch])
        first=self.lower[ix]
        end=start[ix]+length[ix]-1
        stop=end.clone()
        # As in Phase 10, evaluate only intermediate actions. At most 120
        # additional one-second steps after the first eligible endpoint.
        for lo,hi in ((0,4),(4,20),(20,120)):
            active=((stop==end)&(end-first>lo)).nonzero().flatten()
            if not len(active):
                break
            pos=first[active,None]+torch.arange(lo,hi)
            valid=pos<end[active,None]
            loc=pos[valid]
            bad=self.agent.online(following[loc]).argmax(1)!=action[loc]
            mismatch=torch.zeros_like(valid)
            mismatch[valid]=bad
            stop[active]=torch.where(mismatch,pos,end[active,None]).amin(1)
        s=following[stop]
        y=targets(reward[stop],elapsed[stop],terminal[stop],
                  self.agent.online(s),self.agent.target(s))
        self.exposure.update(zip((x.action for x in batch),elapsed[stop].tolist(),
                                 (stop<end).tolist(),terminal[stop].tolist(),
                                 (stop>first).tolist()))
        return y
