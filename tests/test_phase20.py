import unittest
from types import SimpleNamespace
import torch
from research.ddqn import GAMMA
from research.phase20.core import endpoint,paired
from research.phase20.pilot import agrees,compatible


class FrozenOwnTests(unittest.TestCase):
    def setUp(self):
        self.agent = SimpleNamespace(online=lambda x:torch.tensor([2.,3.]).expand(*x.shape[:-1],2),
                                     target=lambda x:torch.tensor([5.,-2.]))
        state=[0.]*12+[1,0,0]
        self.raw=[dict(state=state,action=int(i>0),seconds=33,reward=-1.,
                       successor=state if i<9 else None) for i in range(10)]

    def test_return_and_greedy_cut(self):
        for mode,n in [("120",132),("C",264),("D",264)]:
            x=endpoint(self.agent,self.raw,mode,True)
            self.assertEqual(x["seconds"],n)
            self.assertAlmostEqual(x["boot"],-2*GAMMA**n)
            self.assertAlmostEqual(x["actual"],-sum(GAMMA**(33*i) for i in range(10)))
            self.assertEqual(x["q"],2)
        self.raw[4]["action"]=0
        with self.assertRaises(ValueError):
            endpoint(self.agent,self.raw,"120",True)

    def test_censoring(self):
        self.assertIsNone(endpoint(self.agent,self.raw[:-1],"120",False)["actual"])
        self.assertEqual(endpoint(self.agent,self.raw[-1:],"120",True)["boot"],0)
        with self.assertRaises(ValueError):
            endpoint(self.agent,self.raw[-1:],"120",False)
        with self.assertRaises(ValueError):
            paired({"unfinished":1},{"unfinished":0})

    def test_both_intersections(self):
        bank={("A",1,j):self.agent for j in ("J1","J2")}
        choices={j:[[500,[0.]*15,1]] for j in ("J1","J2")}
        self.assertEqual(compatible(choices,[("A",1)],bank),[("A",1)])
        choices["J2"][0][2]=0
        self.assertFalse(compatible(choices,[("A",1)],bank))

    def test_tie(self):
        agent=SimpleNamespace(online=lambda x:torch.zeros(*x.shape[:-1],2))
        self.assertTrue(agrees(agent,torch.zeros(2,15),torch.tensor([0,0])))

    def test_scoring(self):
        h=dict(unfinished=0,mean_delay_s=20,seconds=120,forecast=-10,realized=-5,
               prefix=-4,backup=-9,boot=-5,tail=-2.5,actual=-6.5,q=-4,exact120=-4)
        s=dict(h,mean_delay_s=17,forecast=-20,realized=-4,prefix=-3,backup=-13,
               boot=-10,tail=-2,actual=-5)
        r=paired(h,s)
        self.assertEqual(r["spoiled"],1)
        self.assertEqual(r["cost_delta"],3)
        self.assertEqual(r["gap_error"],5.5)
        self.assertEqual(r["endpoint_mae"],10.5)
        self.assertIsNone(paired(h,dict(s,mean_delay_s=20))["gain"])

    def test_crossed_incomplete_grid(self):
        from research.phase20.report import crossed
        g=[dict(seed=s,trace=t,regime="surge",value=3) for s,t in [(11,1),(23,1),(23,2)]]
        x=next(crossed(g,["value"],200))
        self.assertEqual((x["low"],x["mean"],x["high"]),(3,3,3))

    def test_reference_match(self):
        from research.phase20.report import compare
        ref=dict(endpoint_mae=5,anchor_mae=4,anchor_gap_error=3,gap_error=1,
                 no_boot_error=2,backup_ok=1,prefix_ok=1,actual_ok=1,q_ok=1,
                 delay=2,actual=-2,q=-1)
        own=dict(ref,delay=-2,endpoint_mae=3,gap_error=2)
        r=compare(own,ref)
        self.assertEqual((r["endpoint_change"],r["gap_change"],r["delay_reversal"]),(-2,1,1))
        with self.assertRaises(ValueError):
            compare(dict(own,q=2),ref)
