"""A fixed pressure preference plus B's trainable dueling Double DQN."""
from copy import deepcopy
import random
import torch
from research.phase40 import agent as old
from research.phase41.pilot import Trial

FIELDS,ACTIONS,GAMMA = old.FIELDS,old.ACTIONS,old.GAMMA
STEP = .10


def preferred(x):
    # Phase 42 graded pressure, in integer thirds to preserve ties.
    thirds = torch.round(120*x[...,16])
    return (thirds>=0).long()+(thirds>7).long()+(thirds>15).long()


def prior(x):
    distance = (torch.arange(4,device=x.device)-preferred(x).unsqueeze(-1)).abs().to(x.dtype)
    return STEP*(distance.mean(-1,keepdim=True)-distance)


class Net(old.Net):
    def forward(self,x):
        return super().forward(x)+prior(x)


class Agent(old.Agent):
    def __init__(self,seed):
        torch.manual_seed(seed)
        self.rng = random.Random(seed)
        self.online = Net()
        self.target = deepcopy(self.online).requires_grad_(False)
        self.opt = torch.optim.Adam(self.online.parameters(),lr=.0005)
        self.memory = []
        self.updates = 0


class Policy(Trial):
    arm = "B"


def graded():
    # A zero residual makes the prior the sole determinant of action.
    model = Agent(11)
    with torch.no_grad():
        for param in model.online.parameters():
            param.zero_()
    model.target.load_state_dict(model.online.state_dict())
    return model
