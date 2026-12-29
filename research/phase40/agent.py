"""Shared-weight semi-Markov Double DQN. No access to future demand."""
from bisect import bisect_left
from copy import deepcopy
import random
import xml.etree.ElementTree as ET
import torch
from torch import nn
from research.signals import Request,LIGHTS
from research.evaluate import save
from research.train import weights,LIMIT
from research.reporting.phase5 import require

ACTIONS = (0,5,10,15)
GAMMA = .9995
BATCH,SYNC,UPDATES = 64,200,64
FIELDS = [side+"_"+lane+"_"+feature for side in ("green","red") for lane in ("a","b")
          for feature in ("queue","moving","trend","downstream")]
FIELDS += ["pressure","down_queue","down_count","reverse_queue","peer_green","peer_red",
           "pending","outstanding","recent_arrivals","J2","phase2","peer_age"]+[f"peer_phase{i}" for i in range(4)]


class Net(nn.Module):
    def __init__(self):
        super().__init__()
        self.body = nn.Sequential(nn.Linear(len(FIELDS),64),nn.ReLU(),nn.Linear(64,64),nn.ReLU())
        self.value = nn.Linear(64,1)
        self.adv = nn.Linear(64,len(ACTIONS))

    def forward(self,x):
        h = self.body(x)
        a = self.adv(h)
        return self.value(h)+a-a.mean(-1,keepdim=True)


def target(reward,discount,online,frozen):
    return reward+discount*frozen.gather(1,online.argmax(1,keepdim=True)).squeeze(1)


class Agent:
    def __init__(self,seed):
        torch.manual_seed(seed)
        self.rng = random.Random(seed)
        self.online = Net()
        self.target = deepcopy(self.online).requires_grad_(False)
        self.opt = torch.optim.Adam(self.online.parameters(),lr=.0005)
        self.memory = []
        self.updates = 0

    def fit(self,batch):
        self.memory.extend(batch)
        x,a,r,g,y = map(torch.tensor,zip(*self.memory))
        losses = []
        for _ in range(UPDATES):
            i = self.rng.sample(range(len(x)),BATCH)
            with torch.no_grad():
                label = target(r[i],g[i],self.online(y[i]),self.target(y[i]))
            pred = self.online(x[i]).gather(1,a[i,None]).squeeze(1)
            loss = nn.functional.smooth_l1_loss(pred,label)
            self.opt.zero_grad()
            loss.backward()
            nn.utils.clip_grad_norm_(self.online.parameters(),5,error_if_nonfinite=True)
            self.opt.step()
            self.updates += 1
            if self.updates%SYNC==0:
                self.target.load_state_dict(self.online.state_dict())
            losses.append(loss.item())
        return sum(losses)/len(losses)


def observation(groups,j,phase,q,n,old,peer,pending,outstanding,arrivals):
    k = "J2" if j=="J1" else "J1"
    x,p = [],[]
    for h in (phase,2-phase):
        pressure = 0
        for lane,exits in sorted(groups[j,h].items()):
            down = sum(q[d] for d in exits)/len(exits)
            x.extend([q[lane]/40,(n[lane]-q[lane])/40,(q[lane]-old[lane])/20,down/40])
            pressure += q[lane]-down
        p.append(pressure)
    out,back = ("E1_0","-E1_0") if j=="J1" else ("-E1_0","E1_0")
    h,age = peer
    x.extend([(p[0]-p[1])/40,q[out]/40,n[out]/40,q[back]/40])
    x.extend(sum(q[l] for l in groups[k,z])/80 for z in (h//2*2,2-h//2*2))
    x.extend([pending/800,outstanding/1000,arrivals/30,float(j=="J2"),phase/2,age/60])
    x.extend(float(h==i) for i in range(4))
    require(len(x)==len(FIELDS),"Schema")
    return x


def reward_step(outstanding,stopped):
    return -(outstanding+2*stopped)/10000


def transition(event,t,next_x,terminal):
    dt = t-event["t"]
    require(dt>0 and (terminal or dt==33+ACTIONS[event["index"]]),"Duration")
    return event["state"],event["index"],event["return"],0. if terminal else GAMMA**dt,next_x


class Policy:
    def __init__(self,name,agent,route,epsilon):
        self.policy_name,self.a,self.eps = name,agent,epsilon
        self.due = sorted(float(v.get("depart")) for v in ET.parse(route).findall("vehicle"))

    def start(self,c,out,groups):
        self.out,self.groups = out,groups
        self.t,self.pending,self.outstanding = 0,0,0
        self.clocks,self.active,self.history = {},{},[]
        self.qhistory,self.arrived = [dict.fromkeys((k for g in groups.values() for k in g),0)],[0]
        self.batch = []
        self.before = weights(self.a)

    def act(self,j,clock,q,n,request):
        self.clocks[j] = clock
        if clock.phase%2 or clock.age<30:
            return Request.HOLD
        if clock.age==30:
            require(clock.legal()==("hold","switch"),"Mask")
            peer = self.clocks["J2" if j=="J1" else "J1"]
            x = observation(self.groups,j,clock.phase,q,n,self.qhistory[-31],
                (peer.phase,peer.age),self.pending,self.outstanding,self.arrived[-1]-self.arrived[-31])
            if j in self.active:
                self.batch.append(transition(self.active[j],self.t,x,False))
            with torch.no_grad():
                values = self.a.online(torch.tensor(x)).tolist()
            random_action = self.eps>0 and self.a.rng.random()<self.eps
            idx = self.a.rng.randrange(len(ACTIONS)) if random_action else values.index(max(values))
            e = dict(light=j,t=self.t,phase=clock.phase,state=x,index=idx,random=random_action,values=values)
            e["return"] = 0.
            self.active[j] = e
            self.history.append(e)
        d = ACTIONS[self.active[j]["index"]]
        return Request.SWITCH if clock.age>=30+d else Request.HOLD

    def after_step(self,t,q,r):
        self.t = t+1
        self.qhistory.append(q)
        self.arrived.append(r["arrived"])
        due = bisect_left(self.due,self.t)
        self.pending,self.outstanding = due-r["departed"],due-r["arrived"]
        require(0<=self.pending<=self.outstanding,"Accounting")
        for j,e in self.active.items():
            stopped = sum(q[k] for h in (0,2) for k in self.groups[j,h])
            cost = reward_step(self.outstanding,stopped)
            e["return"] += GAMMA**(t-e["t"])*cost
            if self.t==LIMIT:
                e["return"] -= GAMMA**(self.t-e["t"])*120*self.outstanding/10000

    def finish(self):
        for e in self.active.values():
            self.batch.append(transition(e,self.t,[0.]*len(FIELDS),True))
        save(self.out/"decisions.json",self.history)
        require(weights(self.a)==self.before and len(self.batch)==len(self.history),"Frozen rollout")
        return dict(epsilon=self.eps,weights=self.before,decisions=len(self.history),
            random=sum(e["random"] for e in self.history),updates=self.a.updates)


class Fixed:
    policy_name = "fixed30"

    def start(self,*args):
        pass

    def act(self,*args):
        return Request.SWITCH

    def finish(self):
        return {}
