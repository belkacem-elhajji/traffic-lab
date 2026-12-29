import unittest

from research.ddqn import Agent,GAMMA
from research.phase11.core import prefixes,evaluate,mix,cut,Endpoint,swap_pairs


class DiagnosticTests(unittest.TestCase):
    def test_terminal_and_discount(self):
        s=(0.,)*12+(1.,0.,0.)
        x=[dict(state=s,action=1,seconds=33,reward=1.,successor=s),
           dict(state=s,action=0,seconds=3,reward=2.,successor=None)]
        p=next(evaluate(Agent(11),[prefixes(x)]))
        self.assertAlmostEqual(p[-1].target,1+2*GAMMA**33)
        self.assertEqual(p[-1].discount,0.)
        self.assertEqual(p[-1].seconds,36)
        with self.assertRaises(ValueError):
            prefixes(x[:1])

    def test_mixture_and_cap(self):
        p=[Endpoint(t,1.,GAMMA**t,2.,t==2) for t in (1,2,120)]
        self.assertEqual(cut(p),1)
        self.assertEqual(mix(p,1,1)[0],p[-1].target)
        self.assertAlmostEqual(mix(p,1,.9)[0],.1*p[1].target+.9*p[2].target)
        self.assertAlmostEqual(mix(p,1,.9)[4],.9)
        self.assertAlmostEqual(mix(p,1,.9)[3],.1*GAMMA**2+.9*GAMMA**120)
        with self.assertRaises(ValueError):
            mix(p,1,1.1)

    def test_swap_only_mutually_legal_distinct_times(self):
        paths=[[Endpoint(i,0.,0.,0.,i==n) for i in times]
               for n,times in [(1,[1,5,120]),(5,[1,5,120]),(7,[1,7,120])]]
        self.assertEqual(list(swap_pairs(paths)),[(1,0,0,1)])


    def test_overlap_and_later_evidence(self):
        from research.phase11.bootstrap import score
        g=[dict(ref=2.,late=-1.,reward_gap=3.,gap=-4.,delay=None),
           dict(ref=-2.,late=2.,reward_gap=1.,gap=-2.,delay=1.)]
        result=score(g)
        self.assertEqual((result["to_wrong"],result["to_right"]),(1,1))
        self.assertEqual(result["delay_n"],1)
        self.assertEqual(result["residual_agree"],2)

    def test_tied_ranks(self):
        from research.phase11.report import ranks
        self.assertEqual(list(ranks([4,1,1,9])),[3,1.5,1.5,4])
