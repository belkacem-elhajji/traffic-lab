"""Approach-aware shared Double DQN. Decisions precede both signal changes."""
from bisect import bisect_left
from copy import deepcopy
import math
import random

import torch
from torch import nn
from research.phase40 import agent as old
from research.phase45.offline import schedule
from research.signals import Request
from research.train import LIMIT
from research.reporting.phase5 import require

ACTIONS, GAMMA = old.ACTIONS, old.GAMMA
LOCAL = ["queue","moving","trend","downstream","eta5","eta10","eta15","eta30",
         "recent15","recent120","pending","mean120","external","max_downstream"]
FIELDS = [side+"_"+lane+"_"+key for side in ("green","red") for lane in ("a","b")
          for key in LOCAL] + old.FIELDS[16:] + ["demand_balance","pending_balance"]
WIDTH = len(LOCAL)


class Net(nn.Module):
    def __init__(self):
        super().__init__()
        self.approach = nn.Sequential(nn.Linear(WIDTH,24),nn.SiLU(),nn.Linear(24,16),nn.SiLU())
        self.joint = nn.Sequential(nn.Linear(64+len(FIELDS)-4*WIDTH,96),nn.SiLU(),
                                   nn.Linear(96,64),nn.SiLU())
        self.value = nn.Linear(64,1)
        self.adv = nn.Linear(64,len(ACTIONS))

    def forward(self,x):
        local = x[..., :4*WIDTH].unflatten(-1,(4,WIDTH))
        h = self.joint(torch.cat((self.approach(local).flatten(-2),x[..., 4*WIDTH:]),-1))
        a = self.adv(h)
        return self.value(h)+a-a.mean(-1,keepdim=True)


class Agent(old.Agent):
    # Reuse the audited online-selection/target-evaluation update and replay budget.
    def __init__(self,seed):
        torch.manual_seed(seed)
        self.rng = random.Random(seed)
        self.online = Net()
        self.target = deepcopy(self.online).requires_grad_(False)
        self.opt = torch.optim.Adam(self.online.parameters(),lr=.0005)
        self.memory = []
        self.updates = 0


def bins(samples):
    counts = [0]*4
    for distance,speed in samples:
        if speed<.1:
            continue
        i = bisect_left((5,10,15,30),max(0,distance)/speed)
        if i<4:
            counts[i] += 1
    return counts


def demand(starts,entered,t):
    due = bisect_left(starts,t)
    require(0<=entered<=due,"Entry accounting")
    return [due-bisect_left(starts,t-15),due-bisect_left(starts,t-120),due-entered]


def cost(outstanding,queues,means):
    # Avoid charging a stale fairness penalty once the lane has cleared.
    persistent = max(min(q,m) for q,m in zip(queues,means,strict=True))
    return (outstanding+2*sum(queues)+2*persistent)/10000


def close(e,t,outstanding):
    dt = t-e["t"]
    require(dt>0,"Empty interval")
    e["return"] = e["raw"]*(1-GAMMA**33)/(1-GAMMA**dt)
    if t==LIMIT:
        e["return"] -= GAMMA**dt*120*outstanding/10000


class Policy(old.Policy):
    def __init__(self,name,agent,route,epsilon):
        super().__init__(name,agent,route,epsilon)
        self.requests = schedule(route)

    def start(self,c,out,groups):
        import traci.constants as tc
        super().start(c,out,groups)
        self.conn = c
        self.ids = tc.VAR_DEPARTED_VEHICLES_IDS
        c.simulation.subscribe([tc.VAR_ARRIVED_VEHICLES_NUMBER,tc.VAR_DEPARTED_VEHICLES_NUMBER,
            tc.VAR_COLLIDING_VEHICLES_NUMBER,tc.VAR_TELEPORT_STARTING_VEHICLES_NUMBER,self.ids])
        self.lanes = {j:[k for h in (0,2) for k in groups[j,h]] for j in ("J1","J2")}
        self.length = {l:c.lane.getLength(l) for l in self.qhistory[0]}
        self.total = dict.fromkeys(self.length,0)
        origins = {l for _,l in self.requests.values()}
        self.starts = {l+"_0":sorted(t for t,k in self.requests.values() if l==k) for l in origins}
        self.entered = dict.fromkeys(self.starts,0)

    def mean(self,l):
        return self.total[l]/min(self.t,120)

    def arrivals(self,l,n,q):
        if n==q:
            return [0]*4
        v = self.conn.vehicle
        ids = self.conn.lane.getLastStepVehicleIDs(l)
        require(len(ids)==n,"Lane count")
        return bins((self.length[l]-v.getLanePosition(i),v.getSpeed(i)) for i in ids)

    def state(self,j,h,q,n):
        peer = self.clocks["J2" if j=="J1" else "J1"]
        base = old.observation(self.groups,j,h,q,n,self.qhistory[-31],(peer.phase,peer.age),
                               self.pending,self.outstanding,self.arrived[-1]-self.arrived[-31])
        x,requests = [],[]
        for phase in (h,2-h):
            for l,exits in sorted(self.groups[j,phase].items()):
                i = 4*len(requests)
                x.extend(base[i:i+4])
                x.extend(v/10 for v in self.arrivals(l,n[l],q[l]))
                d = demand(self.starts.get(l,()),self.entered.get(l,0),self.t)
                requests.append(d)
                x.extend([d[0]/10,d[1]/50,d[2]/400,self.mean(l)/40,float(l in self.starts),
                          max(q[k] for k in exits)/40])
        x.extend(base[16:])
        for i in (1,2):
            a,b,c,d = [r[i] for r in requests]
            x.append((a+b-c-d)/(1+a+b+c+d))
        require(len(x)==len(FIELDS) and all(map(math.isfinite,x)),"Observation")
        return x

    def act(self,j,clock,q,n,request):
        self.clocks[j] = clock
        if clock.phase%2 or clock.age<30:
            return Request.HOLD
        if clock.age==30:
            require(clock.legal()==("hold","switch"),"Mask")
            x = self.state(j,clock.phase,q,n)
            if j in self.active:
                close(self.active[j],self.t,self.outstanding)
                self.batch.append(old.transition(self.active[j],self.t,x,False))
            with torch.no_grad():
                values = self.a.online(torch.tensor(x)).tolist()
            explore = self.eps>0 and self.a.rng.random()<self.eps
            idx = self.a.rng.randrange(len(ACTIONS)) if explore else values.index(max(values))
            e = dict(light=j,t=self.t,phase=clock.phase,state=x,index=idx,random=explore,values=values,raw=0.)
            self.history.append(e)
            self.active[j] = e
        return Request.SWITCH if clock.age>=30+ACTIONS[self.active[j]["index"]] else Request.HOLD

    def after_step(self,t,q,r):
        self.t = t+1
        self.qhistory.append(q)
        self.arrived.append(r["arrived"])
        for i in self.conn.simulation.getSubscriptionResults()[self.ids]:
            d,l = self.requests[i]
            require(d<=t,"Future request")
            self.entered[l+"_0"] += 1
        require(sum(self.entered.values())==r["departed"],"Departure count")
        due = bisect_left(self.due,self.t)
        self.pending,self.outstanding = due-r["departed"],due-r["arrived"]
        require(0<=self.pending<=self.outstanding,"Accounting")
        for l in self.total:
            self.total[l] += q[l]-(self.qhistory[-121][l] if self.t>120 else 0)
        for j,e in self.active.items():
            lanes = self.lanes[j]
            charge = cost(self.outstanding,[q[l] for l in lanes],[self.mean(l) for l in lanes])
            e["raw"] -= GAMMA**(t-e["t"])*charge

    def finish(self):
        for e in self.active.values():
            close(e,self.t,self.outstanding)
            self.batch.append(old.transition(e,self.t,[0.]*len(FIELDS),True))
        old.save(self.out/"decisions.json",self.history)
        require(old.weights(self.a)==self.before and len(self.batch)==len(self.history),"Frozen rollout")
        return dict(epsilon=self.eps,weights=self.before,decisions=len(self.history),
                    random=sum(e["random"] for e in self.history),updates=self.a.updates)
