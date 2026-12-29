import unittest
import numpy as np
from research.phase18.core import scores, assess, resample
from research.phase18.pilot import eligible


class PairedTests(unittest.TestCase):
    def test_gate(self):
        s=(.25,)*1+(0,)*11+(1,0,0)
        self.assertTrue(eligible(400,s,400))
        for t,x in [(399,s),(1300,s),(500,(.225,)+s[1:]),(401,s[:-1]+(.1,))]:
            self.assertFalse(eligible(t,x,400))

    def test_window(self):
        x=scores({"queue":[999]+[-1]*241},1)
        self.assertEqual(x["queue_1.0_120"],-120)
        self.assertEqual(x["queue_1.0_full"],-241)
        self.assertAlmostEqual(x["queue_0.995_240"],-(1-.995**240)/.005)
        self.assertEqual(scores({"a":[-1]},0)["a_1.0_240"],-1)

    def test_direction(self):
        self.assertEqual(assess(-3,1),(1,0))
        self.assertEqual(assess(3,1),(0,3))
        self.assertEqual(assess(3,0),(.5,1.5))
        self.assertEqual(assess(0,1),(None,0))

    def test_cluster(self):
        rows=[dict(regime=r,trace=t) for r,t in zip("aaab",[1,1,2,3])]
        w=resample(rows,100)
        np.testing.assert_allclose(w.sum(axis=1),1)
        np.testing.assert_array_equal(w[:,0],w[:,1])
        self.assertTrue(np.all(w[:,3]>0))

