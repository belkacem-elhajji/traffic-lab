import random
import unittest

import torch

from research.ddqn import Agent
from research.phase15.pilot import stream,restore


class ContinuationTests(unittest.TestCase):
    def test_exact_stream(self):
        r=random.Random(23)
        draws,prefix,end=stream(r.getstate(),2700)
        self.assertEqual(len(draws),750)
        for i,row in enumerate(draws,1):
            self.assertEqual(row,r.sample(range(2700),128))
            if i==150:
                self.assertEqual(prefix,r.getstate())
        self.assertEqual(end,r.getstate())

    def test_reject_wrong_rng_or_target(self):
        a=Agent(11)
        data=dict(update=150,rng=(),target=Agent(12).target.state_dict())
        with self.assertRaisesRegex(ValueError,"RNG"):
            restore(a,data,(1,))
        with self.assertRaisesRegex(ValueError,"Target"):
            restore(a,data,())

    def test_age_variation_is_not_traffic_sensitivity(self):
        from research.phase15.signals import summarize
        def step(age,a):
            return dict(action=a,state=[0.]*12+[1.,0.,(age-30)/30])
        log=[step(30,0),step(31,1)]
        self.assertEqual(summarize(log)["varying_clocks"],0)
        self.assertEqual(summarize(log+[step(30,1)])["varying_clocks"],1)

    def test_controlled_edit_is_distinct_from_observed_variation(self):
        from research.phase15.report import decisions
        x=[0.]*12+[1.,0.,0.]
        data=[("light",0,2000,name,x,x) for name in ("real","red_queue")]
        result=decisions(data,torch.tensor([-1.,-1.]),torch.tensor([-1.,1.]))
        self.assertEqual(result["sensitive"],1)
        self.assertEqual(result["varying_clocks"],0)
