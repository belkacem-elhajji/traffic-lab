import unittest
from types import SimpleNamespace
import torch
from research.phase19.core import boundary,predict,comparison
from research.ddqn import GAMMA


def steps():
    state=[0.]*12+[1,0,0]
    return [dict(state=state,action=0,seconds=33,reward=-1.,successor=state if i<9 else None)
            for i in range(10)]


class FrozenTests(unittest.TestCase):
    def test_windows(self):
        raw=steps()
        g=[0]*10
        g[2]=g[5]=1
        self.assertEqual(boundary(raw,"120",g),(4,132))
        self.assertEqual(boundary(raw,"C",g),(5,165))
        self.assertEqual(boundary(raw,"D",g),(8,264))

    def test_selection_and_tail(self):
        a=SimpleNamespace(online=lambda x:torch.tensor([[0.,1.]]*len(x)),
                          target=lambda x:torch.tensor([5.,-2.]))
        out=predict(a,steps(),"120",True)
        self.assertAlmostEqual(out["boot"],-2*GAMMA**132)
        self.assertAlmostEqual(out["actual"],-sum(GAMMA**(33*i) for i in range(10)))
        self.assertEqual(out["match"],0)
        self.assertIsNone(predict(a,steps()[:-1],"120",False)["tail"])

    def test_terminal(self):
        a=SimpleNamespace(online=lambda x:torch.zeros(len(x),2))
        self.assertEqual(predict(a,steps()[-2:],"120",True)["boot"],0)
        with self.assertRaises((ValueError,RuntimeError,AssertionError)):
            predict(a,steps()[-2:],"120",False)

    def test_flip(self):
        h=dict(prefix=0,backup=0,behavior=0,boot=0,q=0,tail=0,actual=0,match=1)
        s=dict(h,prefix=-1,backup=2,boot=3,tail=2,actual=1)
        self.assertEqual(comparison(h,s,-5)["fixed"],1)
        self.assertEqual(comparison(h,s,5)["spoiled"],1)
        self.assertEqual(comparison(h,dict(s,backup=-2),-5)["amplified"],1)
