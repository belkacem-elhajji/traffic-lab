import unittest

from research.phase12.pilot import design,eligible


class BranchTests(unittest.TestCase):
    def test_balance(self):
        cases=list(design())
        self.assertEqual(len({c["trace"] for c in cases}),12)
        self.assertTrue(all(2000<=c["trace"]<3000 for c in cases))
        self.assertEqual(len({(c["regime"],c["phase"],c["light"]) for c in cases}),12)

    def test_eligibility(self):
        c=next(design())
        s=(0.,)*12+(1.,0.,0.)
        self.assertTrue(eligible(c,450,"J1",s))
        self.assertFalse(eligible(c,449,"J1",s))
        self.assertFalse(eligible(c,450,"J2",s))
        self.assertFalse(eligible(c,450,"J1",s[:-1]+(1/30,)))
        self.assertFalse(eligible(c,450,"J1",s[:12]+(0.,1.,0.)))

from research.phase12.audit import split, endpoint, differences
from research.ddqn import GAMMA
import torch


class EstimateTests(unittest.TestCase):
    def raw(self):
        s=(0.,)*12+(1.,0.,0.)
        return [dict(state=s,action=0,seconds=t,reward=-1.,successor=s if i<4 else None)
                for i,t in enumerate([33,33,33,33,19])]

    def test_tail_discounter(self):
        class Model:
            online=staticmethod(lambda x:torch.tensor([2.,3.]))
            target=staticmethod(lambda x:torch.tensor([10.,-7.]))
        out=endpoint(Model(),self.raw(),True)
        self.assertEqual(out["seconds"],132)
        self.assertAlmostEqual(out["boot"],-7*GAMMA**132)
        self.assertAlmostEqual(out["tail"],-GAMMA**132)
        self.assertAlmostEqual(out["actual"],-sum(GAMMA**t for t in (0,33,66,99,132)))
        self.assertAlmostEqual(out["live_boot"],3*GAMMA**132)
        self.assertEqual(differences(out,out)["backup"],0.)

    def test_terminal_early(self):
        n,r,s,rest=split(self.raw()[-1:],True)
        self.assertEqual((n,r,s,rest),(19,-1.,None,0.))

    def test_censoring(self):
        raw=self.raw()
        raw[-1]["successor"]=raw[0]["state"]
        self.assertIsNone(split(raw,False)[-1])
        with self.assertRaises(ValueError):
            split(raw[:2],False)

    def test_equal_duration_cancels_common_bias(self):
        from research.phase12.decompose import breakdown
        h=dict(target=-8.,remainder=-3.,discount=.5,backup=-4.,actual=-1.5)
        s=dict(target=-7.,remainder=-2.,discount=.5,backup=-3.5,actual=-1.)
        self.assertEqual(breakdown(h,s),(0.,0.))
        s.update(discount=.25,backup=-1.75,actual=-.5)
        self.assertEqual(breakdown(h,s),(1.25,0.))

    def test_cluster_resampling(self):
        from research.phase12.report import bootstrap
        g=[dict(seed=s,trace=t,value=2.) for s in range(5) for t in (2120,2123,2126,2129)]
        row=next(bootstrap(g,["value"]))
        self.assertEqual((row["n"],row["mean"],row["low"],row["high"]),(20,2.,2.,2.))
