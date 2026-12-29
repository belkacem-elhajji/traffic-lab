import unittest
import numpy as np
from research.phase23.collect import target,eligible
from research.phase23.loader import fold
from research.phase23.core import encode_branch,validate_pair


class MatchedTests(unittest.TestCase):
    def setUp(self):
        self.s = [.25,0,0]+[0]*9+[1,0,0]

    def test_strata(self):
        for j in ("J1","J2"):
            for regime in (0,1):
                grid = [target(i,j) for i in range(regime,80,2)]
                for phase in (0,2):
                    for age in (30,35,45,55):
                        self.assertEqual(sum(r["phase"]==phase and r["age"]==age for r in grid),5)
        self.assertTrue(eligible(400,self.s,target(0,"J1")))
        self.assertFalse(eligible(400,[.225]+self.s[1:],target(0,"J1")))
        self.assertFalse(eligible(1400,self.s,target(0,"J1")))
        for i in range(5):
            self.assertEqual(sum(fold(t)==i for t in range(1300,1380)),16)

    def test_discount_and_legal_boundary(self):
        raw = [dict(state=self.s,action=1,successor=self.s,seconds=33,reward=0.) for _ in range(60)]
        raw[-1]["successor"] = None
        series = dict(queue=np.zeros(1980),outstanding=-np.ones(1980))
        w = encode_branch(raw,series,True)
        self.assertEqual(w["original"]["seconds"],132)
        self.assertEqual(w["undiscounted"]["reward"],-1815)
        self.assertAlmostEqual(w["discounted"]["bootstrap"],.9995**1815)
        self.assertAlmostEqual(w["discounted"]["reward"],-(1-.9995**1815)/.0005)
        with self.assertRaises(ValueError):
            encode_branch(raw,series,False)

    def test_terminal_and_pair(self):
        x = dict(state=self.s,action=0,successor=None,seconds=1,reward=-1.)
        w = encode_branch([x],dict(queue=np.array([-1.]),outstanding=np.array([-2.])),True)
        self.assertEqual(w["discounted"]["bootstrap"],0)
        pair = dict(state=self.s,branches=[dict(action=i,windows=w,unfinished=0) for i in (0,1)])
        validate_pair(pair)
        pair["branches"][1]["action"] = 0
        with self.assertRaises(ValueError):
            validate_pair(pair)
        with self.assertRaises(ValueError):
            encode_branch([x,x],dict(queue=np.zeros(2),outstanding=np.zeros(2)),True)

    def test_controller_path(self):
        from research.phase23.core import transfer
        class Scalar:
            def choose(self,state):
                return int(state[1]>state[0])
        self.assertEqual(transfer(Scalar(),[(1,[1,1],0),(2,[1,2],1)]),0)
        self.assertEqual(transfer(Scalar(),[(1,[1,1],1)]),1)
