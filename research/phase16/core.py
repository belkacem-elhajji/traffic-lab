"""State sufficiency and matched sample support, without fitting parameters."""
import numpy as np
import torch

from research.ddqn import Agent
from research.phase9.sensitivity import decode,GROUPS
from research.reporting.phase5 import require
from research.signals import Request,policy


def features(state):
    # Four (halted, present, sum of queues on the three exit lanes) triples.
    return tuple(round(v*(120 if i%3==2 else 40)) for i,v in enumerate(state[:12]))


def gap(s):
    f=features(s)
    p=[3*f[i]-f[i+2] for i in range(0,12,3)]
    delta=sum(p[2:])-sum(p[:2])
    return (delta if s[12] else -delta)/3


@torch.no_grad()
def analytic():
    """Construct an existence witness with the production MLP. No optimizer."""
    net=Agent(0).online.eval().requires_grad_(False)
    for param in net.parameters():
        param.zero_()
    # Thirds of vehicles, one active phase gate. A half-unit tie buffer
    # separates an exact tie from the smallest possible positive difference.
    for i,sign in enumerate((1,-1)):
        for k in range(4):
            w=sign*120*(-1 if k<2 else 1)
            net[0].weight[i,3*k]=w
            net[0].weight[i,3*k+2]=-w
        net[0].weight[i,13-i]=-1024
        net[0].bias[i]=-.5
        net[2].weight[i,i]=1
        net[4].weight[1,i]=1
    return net


def controls(j,s):
    clock,_,q,n=decode(j,s)
    return [int(policy(k,clock,j,GROUPS,q,n)==Request.SWITCH) for k in ("pressure","actuated")]


def bins(value):
    return "red_heavy" if value>=5 else "green_heavy" if value<=-5 else "close"


def coverage(matrix,actions,state,radius):
    dist=np.abs(matrix-np.asarray(features(state))).sum(1)
    left=dist[actions==0]
    right=dist[actions==1]
    require(len(left)>0 and len(right)>0,"Missing action")
    return dict(hold_n=int((left<=radius).sum()),switch_n=int((right<=radius).sum()),
                nearest_hold=int(left.min()),nearest_switch=int(right.min()))


def support_sets(states,actions):
    groups={}
    for i,x in enumerate(states):
        groups.setdefault((x[12],x[13],x[14]),[]).append(i)
    for key,idx in groups.items():
        groups[key]=(np.array([features(states[i]) for i in idx]),np.array([actions[i] for i in idx]))
    return groups
