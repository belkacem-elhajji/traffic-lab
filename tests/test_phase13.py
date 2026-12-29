import random
import unittest

import numpy as np

from research.phase13.replay import counts,mix
from research.phase13.reward import components
from research.phase13.paired import constant,compare
from research.phase13.report import direction
from research.phase11.core import Endpoint
from research.ddqn import GAMMA


class FrozenAuditTests(unittest.TestCase):
    def test_exact_draws(self):
        r=random.Random(12)
        freq,state,first=counts(r.getstate(),2700)
        batches=[r.sample(range(2700),128) for _ in range(150)]
        self.assertEqual(first,batches[0])
        self.assertEqual(state,r.getstate())
        np.testing.assert_array_equal(freq,np.bincount(np.ravel(batches),minlength=2700))

    def test_exposure(self):
        x=mix(np.array([1,2,1]),np.array([0,1,0]),np.array([True,False,False]),
              np.array([True,True,False]),np.array([0,1,2]))
        self.assertEqual(x["hold"],50)
        self.assertAlmostEqual(x["hold30"],100/3)
        self.assertEqual(x["warm"],25)

    def test_delayed_penalty(self):
        x=components([1,0,3],[0,2,0],.5)
        self.assertAlmostEqual(x["actual"],-.0275)
        self.assertAlmostEqual(x["undiscounted"],-.06)
        self.assertAlmostEqual(x["halted"]+x["pending"],x["actual"])
        with self.assertRaises(ValueError):
            components([0],[-1])

    def test_unequal_intervals(self):
        self.assertGreater(constant(1),constant(33))
        exact=-1/(1-GAMMA)
        self.assertAlmostEqual(constant(1,exact),constant(33,exact))

    def test_earliest_cut(self):
        h=[Endpoint(1,-1,.995,0,True),Endpoint(120,-70,.54,0,False)]
        s=[Endpoint(33,-30,.84,0,False),Endpoint(120,-65,.54,0,False)]
        result=compare(h,s)
        self.assertEqual(result["hard_gap"],-64)
        self.assertEqual(result["full_gap"],5)
        self.assertEqual(direction(1e-10),0)
