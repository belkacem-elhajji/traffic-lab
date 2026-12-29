"""Watkins-style binary trace coefficients for deterministic greedy DDQN."""
from collections import Counter
import torch
from research.ddqn import DIM, GAMMA, targets
from research.signals import Signal


def free(s):
    if len(s) != DIM or tuple(s[-3:-1]) not in ((1,0),(0,1)):
        raise ValueError("Phase mask")
    clock = Signal(0 if s[-3] else 2, 30+round(s[-1]*30))
    if clock.legal() != ("hold","switch") or abs(clock.age-30-s[-1]*30)>1e-5:
        raise ValueError("Forced decision")


class Trace:
    """Cache prefixes of eligible Phase 8 windows. Sampling remains unchanged."""
    def __init__(self, agent):
        self.agent = agent
        self.index = {}
        self.hist = Counter()
        self.tables = None

    def append(self, raw, items, warm=False):
        for x in raw:
            free(x.state)
            if x.successor is not None:
                free(x.successor)
            if x.action not in (0,1) or x.seconds < 1:
                raise ValueError("Bad interval")
        if not items:
            return
        offset = len(self.index)
        if offset+len(items) != len(self.agent.replay):
            raise ValueError("Replay evicted or changed")
        rows = []
        for i, item in enumerate(items):
            self.index[id(item)] = i+offset
            elapsed, reward, row = 0, 0., []
            for k in range(i,len(raw)):
                step = raw[k]
                reward += GAMMA**elapsed * step.reward
                elapsed += step.seconds
                last = elapsed == item.seconds
                row.append((reward, elapsed, step.successor is None,
                            -1 if last else raw[k+1].action, step.successor or (0.,)*DIM))
                if last:
                    break
            if elapsed != item.seconds or reward != item.reward or step.successor != item.successor:
                raise ValueError("Window mismatch")
            rows.append(row)
        # One flat row per possible stopping point. Endpoints never trigger a cut.
        start, length, flat = [], [], []
        base = 0 if self.tables is None else len(self.tables[2])
        for row in rows:
            start.append(base+len(flat))
            length.append(len(row))
            flat.extend(row)
        columns = [torch.tensor(x) for x in (start,length,*zip(*flat),[warm]*len(rows))]
        self.tables = columns if self.tables is None else [
            torch.cat((a,b)) for a,b in zip(self.tables,columns)]

    @torch.no_grad()
    def backup(self, batch):
        start, length, reward, elapsed, terminal, action, following, warm = self.tables
        ix = torch.tensor([self.index[id(x)] for x in batch])
        first, size = start[ix], length[ix]
        end = first + size - 1
        stop = end.clone()
        # Check short prefixes first to avoid evaluating long discarded suffixes.
        for lo, hi in ((0,4),(4,20),(20,119)):
            active = ((stop == end) & (size > lo+1)).nonzero().flatten()
            if not len(active):
                break
            pos = first[active,None] + torch.arange(lo,hi)
            valid = pos < end[active,None]
            loc = pos[valid]
            bad = self.agent.online(following[loc]).argmax(1) != action[loc]
            mismatch = torch.zeros_like(valid)
            mismatch[valid] = bad
            stop[active] = torch.where(mismatch, pos, end[active,None]).amin(1)
        s = following[stop]
        y = targets(reward[stop], elapsed[stop], terminal[stop],
                    self.agent.online(s), self.agent.target(s))
        self.hist.update(zip(warm[ix].tolist(), elapsed[end].tolist(), elapsed[stop].tolist(),
                             (stop < end).tolist(), (stop == first).tolist(), terminal[end].tolist()))
        return y

    def loss(self, batch):
        pred = self.agent.online(torch.tensor([x.state for x in batch], dtype=torch.float32))
        chosen = pred.gather(1,torch.tensor([[x.action] for x in batch])).flatten()
        return torch.nn.functional.smooth_l1_loss(chosen,self.backup(batch))

    def flush(self):
        rows = [[*key,n] for key,n in sorted(self.hist.items())]
        self.hist.clear()
        return rows

