"""Known-answer checks using the production controller and DDQN target function."""
import torch

from research.ddqn import GAMMA, Interval, targets
from research.preflight import cost
from research.signals import Signal, Request, STATES


def duration(age, action):
    clock = Signal(0, age)
    for n in range(1, 36):
        decision = clock.decide(action)
        clock.observe(decision, decision.next_phase, STATES[decision.next_phase])
        if len(clock.legal()) == 2:
            return n
    raise ValueError("No free decision")


def discounted(values):
    return sum(GAMMA**i * v for i, v in enumerate(values))


def backup(values, n, continuation):
    interval = Interval((), 0)
    for r in values[:n]:
        interval.add(r)
    q = torch.tensor([[continuation, continuation-1]], dtype=torch.float64)
    return targets(torch.tensor([interval.reward], dtype=torch.float64),
                   torch.tensor([n], dtype=torch.float64), torch.tensor([False]), q, q).item()


def toy():
    # Ten vehicles waiting on red. A switch gives three seconds of yellow,
    # then one departure per second. A hold delays the same sequence by one second.
    constant = [cost(10, 0)]*60
    serving = [cost(max(0, 10-max(0, t-2)), 0) for t in range(60)]
    wait = [cost(10, 0)] + serving[:-1]
    result = []
    for case, h, s in (("constant", constant, constant), ("red_queue", wait, serving)):
        for age in (30, 59):
            nh, ns = duration(age, Request.HOLD), duration(age, Request.SWITCH)
            def gap(fraction):
                return (backup(s, ns, fraction*discounted(s[ns:])) -
                        backup(h, nh, fraction*discounted(h[nh:])))
            result.append(dict(case=case, age=age, hold_seconds=nh, switch_seconds=ns,
                               zero_tail=gap(0), half_tail=gap(.5), exact_tail=gap(1),
                               equal_time=discounted(s)-discounted(h)))
    return result
