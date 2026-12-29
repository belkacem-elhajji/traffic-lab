"""Independent decision-time Double DQN. No training entry point."""
from collections import deque
from copy import deepcopy
from dataclasses import dataclass
import random

import torch
from torch import nn

from research.signals import MAX_GREEN, MIN_GREEN, Request

GAMMA = .995
BATCH = 128
SYNC = 1000
DIM = 15
ACTIONS = (Request.HOLD, Request.SWITCH)


def encode(j, clock, groups, queues, counts):
    if clock.legal() != ("hold", "switch"):
        raise ValueError("No free decision")
    values = []
    for phase in (0, 2):
        for lane, exits in sorted(groups[j, phase].items()):
            values.extend((queues[lane]/40, counts[lane]/40,
                           sum(queues[k] for k in exits)/(40*len(exits))))
    return (*values, float(clock.phase == 0), float(clock.phase == 2),
            (clock.age-MIN_GREEN)/(MAX_GREEN-MIN_GREEN))


@dataclass(frozen=True)
class Transition:
    state: tuple
    action: int
    reward: float
    seconds: int
    successor: tuple | None  # None only on true completion


class Interval:
    """Track one controllable action across compulsory green and yellow."""
    def __init__(self, state, action):
        self.state, self.action = state, action
        self.reward = self.seconds = 0

    def add(self, reward):
        self.reward += GAMMA ** self.seconds * reward
        self.seconds += 1

    def close(self, successor):
        if not self.seconds:
            raise ValueError("Empty action interval")
        return Transition(self.state, self.action, self.reward, self.seconds, successor)


@torch.no_grad()
def targets(reward, seconds, terminal, online, frozen):
    action = online.argmax(dim=1, keepdim=True)
    value = frozen.gather(1, action).squeeze(1)
    return reward + GAMMA ** seconds * value.masked_fill(terminal, 0.)


class Agent:
    def __init__(self, seed):
        self.rng = random.Random(seed)
        with torch.random.fork_rng(devices=[]):
            torch.random.default_generator.manual_seed(seed)
            self.online = nn.Sequential(nn.Linear(DIM, 128), nn.ReLU(), nn.Linear(128, 128),
                                        nn.ReLU(), nn.Linear(128, 2))
        self.target = deepcopy(self.online).eval().requires_grad_(False)
        self.replay = deque(maxlen=100000)
        self.updates = 0
        self.optimizer = None

    @torch.no_grad()
    def choose(self, state, epsilon=0.):
        if not 0 <= epsilon <= 1:
            raise ValueError("Invalid exploration")
        if epsilon and self.rng.random() < epsilon:
            return self.rng.randrange(2)
        return int(self.online(torch.tensor(state, dtype=torch.float32)).argmax())

    def loss(self, batch):
        states = torch.tensor([b.state for b in batch], dtype=torch.float32)
        actions = torch.tensor([[b.action] for b in batch])
        prediction = self.online(states).gather(1, actions).squeeze(1)
        following = torch.tensor([b.successor if b.successor is not None else (0.,)*DIM for b in batch],
                                 dtype=torch.float32)
        with torch.no_grad():
            y = targets(torch.tensor([b.reward for b in batch], dtype=torch.float32),
                        torch.tensor([b.seconds for b in batch]),
                        torch.tensor([b.successor is None for b in batch]),
                        self.online(following), self.target(following))
        return nn.functional.smooth_l1_loss(prediction, y)

    def update(self):
        if len(self.replay) < 2048:
            raise ValueError("Replay warm-up incomplete")
        if self.optimizer is None:
            self.optimizer = torch.optim.Adam(self.online.parameters(), lr=3e-4)
        loss = self.loss(self.rng.sample(self.replay, BATCH))
        self.optimizer.zero_grad(set_to_none=True)
        loss.backward()
        nn.utils.clip_grad_norm_(self.online.parameters(), 10., error_if_nonfinite=True)
        self.optimizer.step()
        self.updates += 1
        if self.updates % SYNC == 0:
            self.target.load_state_dict(self.online.state_dict())
        return loss.item()
