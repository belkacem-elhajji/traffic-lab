import unittest
import torch
from research.phase40.agent import target,transition,Agent,GAMMA,FIELDS,reward_step
from research.phase40.pilot import epsilon


class Phase40(unittest.TestCase):
    def test_double(self):
        v = target(torch.tensor([1.,2.]),torch.tensor([.5,0.]),torch.tensor([[2.,1.],[0.,1.]]),
                   torch.tensor([[4.,9.],[3.,5.]]))
        self.assertEqual(v.tolist(),[3.,2.])

    def test_duration(self):
        for i,d in enumerate((0,5,10,15)):
            e = dict(state=[],index=i,t=30)
            e["return"] = -1.
            self.assertEqual(transition(e,63+d,[],False)[3],GAMMA**(33+d))
            self.assertEqual(transition(e,31,[],True)[3],0.)

    def test_fit(self):
        a = Agent(11)
        x = [0.]*len(FIELDS)
        a.fit([(x,i%4,-.1,.9,x) for i in range(64)])
        self.assertEqual(a.updates,64)
        self.assertEqual(epsilon(30),.1)
        self.assertLess(reward_step(1,0),reward_step(0,0))

    def test_exact_context(self):
        from research.phase40.audit import response
        rows = [dict(light="J1",phase=0,state=[0.]*len(FIELDS)) for _ in range(3)]
        rows[0]["state"][16] = -.25
        rows[1]["state"][16] = .25
        rows[2]["state"][27] = .5
        r = response(rows,[0,2,1])
        self.assertEqual((r["changed_pairs"],r["matched_pairs"],r["pressure_delta"]),(1,1,10))

    def test_target_copy(self):
        a = Agent(23)
        x = [0.]*len(FIELDS)
        a.updates = 136
        a.fit([(x,i%4,-.1,.9,x) for i in range(64)])
        self.assertTrue(all(torch.equal(u,v) for u,v in zip(a.online.parameters(),a.target.parameters())))

    def test_swap(self):
        from research.phase40.probe import contrast
        x = [0.]*len(FIELDS)
        x[12],x[14],x[16] = .25,.1,-.25
        g,r = contrast(dict(state=x,light="J1",phase=0),
            {("J1",0):["a","b"],("J1",2):["-E1_0","d"]})
        self.assertEqual((g[0],g[2],g[16],r[16]),(.25,.1,.25,-.25))
