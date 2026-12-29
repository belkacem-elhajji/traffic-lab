import unittest

from research.phase16.branches import design


class DiagnosticTests(unittest.TestCase):
    def test_validation_balance(self):
        cases=[design(i) for i in range(12)]
        self.assertTrue(all(2000<=c["trace"]<3000 for c in cases))
        cells={(c["regime"],k["phase"],k["light"],k["start"])
               for c in cases for k in c["targets"]}
        self.assertEqual(len(cells),48)
        with self.assertRaises(ValueError):
            design(12)

    def test_exact_pressure_network(self):
        import torch
        from research.phase16.core import analytic,gap
        net=analytic()
        for phase in ((1.,0.),(0.,1.)):
            for down in (0.,1/120,2/120):
                s=(1/40,2/40,down,0.,0.,0.,1/40,1/40,0.,0.,0.,0.,*phase,0.)
                self.assertEqual(net(torch.tensor(s)).argmax().item(),int(gap(s)>0))
                if not down:
                    self.assertEqual(gap(s),0)

    def test_support_excludes_other_clock(self):
        from research.phase16.core import support_sets,coverage
        x=(0.,)*12+(1.,0.,0.)
        y=(0.,1/40)+x[2:]
        z=x[:-1]+(1/30,)
        g=support_sets([x,y,z],[0,1,1])
        self.assertEqual(coverage(*g[x[12:]],x,0)["switch_n"],0)
        self.assertEqual(coverage(*g[x[12:]],x,1)["switch_n"],1)

    def test_delay_sign_and_ties(self):
        from research.phase16.report import compare
        g=[dict(actual=2.,delay=-1.,pressure=0),dict(actual=0.,delay=1.,pressure=1)]
        m=compare(g,"actual")
        self.assertEqual((m["non_ties"],m["delay_correct"]),(1,1))
        self.assertEqual(compare(g,"pressure")["delay_correct"],0)

    def test_hidden_cost(self):
        from research.phase16.report import overlap
        b=dict(seed=11,light="J1",phase=0,age=30,state="a",action=0,seconds=1)
        result=next(overlap([dict(b,initial=-1),dict(b,initial=-2)]))
        self.assertEqual(result["different_cost"],1)
        self.assertEqual(result["both"],0)
