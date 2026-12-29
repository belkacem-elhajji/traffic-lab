import random
import unittest

import torch

from research.ddqn import Agent,Transition,GAMMA
from research.phase8.pilot import windows
from research.phase14.core import MeasuredTrace
from research.phase14.pilot import schedule


class DurationTests(unittest.TestCase):
    def measure(self,durations,bad=(),floor=120,terminal=False):
        a=Agent(1)
        with torch.no_grad():
            for net,values in ((a.online,[1.,2.]),(a.target,[50.,3.])):
                for p in net.parameters():
                    p.zero_()
                net[-1].bias.copy_(torch.tensor(values))
        state=(0.,)*12+(1.,0.,0.)
        raw=[Transition(state,int(i not in bad),-1.,t,
                        None if terminal and i+1==len(durations) else state)
             for i,t in enumerate(durations)]
        items=list(windows(raw,240 if floor else 120))
        a.replay.extend(items)
        trace=MeasuredTrace(a,floor)
        trace.append(raw,items)
        trace.prepare()
        y=trace.backup([items[0]])
        return y.item(),next(iter(trace.exposure))

    def test_floor_and_first_legal_endpoint(self):
        y,(_,n,cut,terminal,extended)=self.measure([33]*8,(1,4))
        self.assertEqual((n,cut,terminal,extended),(132,True,False,False))
        self.assertAlmostEqual(y,-sum(GAMMA**(33*i) for i in range(4))+3*GAMMA**132,5)

    def test_later_disagreement(self):
        _,(_,n,cut,_,extended)=self.measure([1]*240,(119,239))
        self.assertEqual((n,cut,extended),(239,True,True))

    def test_hard_cut(self):
        _,(_,n,cut,_,_)=self.measure([1]*120,(1,),0)
        self.assertEqual((n,cut),(1,True))

    def test_exact_floor(self):
        _,(_,n,cut,_,_)=self.measure([1]*240,(120,))
        self.assertEqual((n,cut),(120,True))

    def test_cap(self):
        _,(_,n,cut,_,_)=self.measure([33]*8,(2,))
        self.assertEqual((n,cut),(264,False))

    def test_terminal(self):
        y,(_,n,cut,terminal,_)=self.measure([1,33],(1,),terminal=True)
        self.assertEqual((n,cut,terminal),(34,False,True))
        self.assertAlmostEqual(y,-1-GAMMA,5)

    def test_draw_schedule(self):
        rng=random.Random(11)
        draws,state=schedule(rng.getstate(),2500)
        self.assertEqual(draws,[rng.sample(range(2500),128) for _ in range(150)])
        self.assertEqual(state,rng.getstate())
