import unittest
from pathlib import Path
import tempfile
import torch
from research.phase47 import agent as a
from research.phase47 import pilot as p


class Redesign(unittest.TestCase):
    def test_arrival_bins(self):
        self.assertEqual(a.bins([(10,2),(20,2),(30,2),(60,2),(61,2),(0,0)]),[1,1,1,1])
        self.assertEqual(a.bins([(30,10),(30,1)]),[1,0,0,1])

    def test_past_only(self):
        self.assertEqual(a.demand([0,105,119,120,121],1,120),[2,3,2])
        self.assertEqual(a.demand([0,105,119],1,120),[2,3,2])
        with self.assertRaises(ValueError):
            a.demand([120],1,120)

    def test_fairness(self):
        self.assertGreater(a.cost(20,[8,0],[8,0]),a.cost(20,[4,4],[4,4]))
        self.assertEqual(a.cost(20,[0,0],[8,0]),a.cost(20,[0,0],[0,0]))

    def test_duration_and_timeout(self):
        for d in a.ACTIONS:
            dt = 33+d
            e = dict(t=0,raw=-sum(a.GAMMA**i for i in range(dt)),state=[],index=a.ACTIONS.index(d))
            a.close(e,dt,50)
            self.assertAlmostEqual(e["return"],-sum(a.GAMMA**i for i in range(33)))
            self.assertEqual(a.old.transition(e,dt,[],False)[3],a.GAMMA**dt)
        e = dict(t=a.LIMIT-2,raw=0.,state=[],index=3)
        a.close(e,a.LIMIT,100)
        self.assertAlmostEqual(e["return"],-a.GAMMA**2*1.2)
        self.assertEqual(a.old.transition(e,a.LIMIT,[],True)[3],0)

    def test_schema(self):
        self.assertEqual(len(set(a.FIELDS)),len(a.FIELDS))
        net = a.Net()
        x = torch.zeros(3,len(a.FIELDS))
        self.assertEqual(tuple(net(x).shape),(3,4))
        torch.testing.assert_close(net(x[0]),net(x)[0])

    def test_synthetic_resume(self):
        p.configure()
        agent = a.Agent(11)
        x = [0.1]*len(a.FIELDS)
        batch = [(x,i%4,-.01,0. if i%7==0 else .97,x) for i in range(64)]
        before = p.weights(agent)
        agent.fit(batch)
        self.assertNotEqual(before,p.weights(agent))
        with tempfile.TemporaryDirectory(dir=p.ROOT/"runs") as tmp:
            dest = Path(tmp)
            p.save(dest/"plan.json",dict(synthetic=True))
            sha = p.checkpoint(dest,agent,11,1)
            other = p.restore(dest/"seed11-1.pt",sha,dest/"plan.json",11,1)
            for _ in range(3):
                self.assertEqual(agent.fit(batch),other.fit(batch))
            self.assertEqual(agent.updates,256)
            self.assertEqual(p.weights(agent),p.weights(other))
            self.assertFalse(all(torch.equal(u,v) for u,v in zip(agent.online.parameters(),agent.target.parameters())))
            p.save(dest/"plan.json",dict(changed=True))
            with self.assertRaises(ValueError):
                p.restore(dest/"seed11-1.pt",sha,dest/"plan.json",11,1)
