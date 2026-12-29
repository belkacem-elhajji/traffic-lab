import unittest
from research.phase41.pilot import reward,level,a


class Rewards(unittest.TestCase):
    def test_constant(self):
        expected = -sum(a.GAMMA**i for i in range(33))
        for dt in (1,33,38,43,48):
            total = -sum(a.GAMMA**i for i in range(dt))
            self.assertEqual(reward("A",total,dt,0,0,0),total)
            self.assertAlmostEqual(reward("B",total,dt,0,0,0),expected)
            self.assertAlmostEqual(reward("B",total-1,dt,0,0,1),expected-1)

    def test_improvement(self):
        g = {("J1",0):{"a":["out"]},("J1",2):{"b":["out"]}}
        x = level(g,"J1",dict(a=8,b=2,out=3),15)
        self.assertEqual(x,41)
        self.assertAlmostEqual(reward("C",-3,33,x,21,0),.2)
        self.assertAlmostEqual(reward("C",-3,33,21,x,1),-1.2)

    def test_equal_budget_and_discount(self):
        from research.phase40.pilot import epsilon as old_eps
        from research.phase41.pilot import EPISODES,epsilon
        self.assertEqual(EPISODES*a.UPDATES,1920)
        self.assertEqual([epsilon(i) for i in range(1,31)],[old_eps(i) for i in range(1,31)])
        for i,extra in enumerate(a.ACTIONS):
            event = dict(state=[],index=i,t=30)
            event["return"] = reward("B",-1,33+extra,0,0,0)
            self.assertEqual(a.transition(event,63+extra,[],False)[3],a.GAMMA**(33+extra))

    def test_direction(self):
        groups = {("J1",0):{"a":["out"]},("J1",2):{"b":["out"]}}
        before = level(groups,"J1",dict(a=12,b=0,out=0),40)
        after = level(groups,"J1",dict(a=6,b=6,out=0),40)
        self.assertGreater(reward("C",-1,33,before,after,0),0)
        self.assertEqual(reward("C",-1,33,before,before,0),0)
