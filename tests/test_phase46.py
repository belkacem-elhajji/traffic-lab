import unittest
from research.phase46.pilot import classify,options
from research.phase46.report import duration,area,summarize


class Matched(unittest.TestCase):
    def test_action_identity(self):
        for d in (5,10,15):
            c = dict(seconds=d)
            self.assertEqual(set(options(d)),{duration(c,"short"),duration(c,"switch")})
            self.assertEqual(len(options(d)),1 if d==5 else 2)

    def test_policy(self):
        for t,m,r,d in ((1499,0,0,0),(1499,1,0,10),(1499,2,1,15),(1500,0,0,15)):
            c = dict(seconds=15,group=classify(t,m,r))
            self.assertEqual(duration(c,"adaptive"),d)

    def test_outstanding(self):
        self.assertEqual(area(5,300,120),120)
        self.assertEqual(area(130,150,120),20)
        self.assertEqual(area(110,120,120),0)
        self.assertEqual(area(240,250,120),0)

    def test_cluster(self):
        rows = [dict(trace=t,seed=1,x=x) for t,x in [(1,3),(1,-3),(2,0)]]
        r, = summarize(rows,["x"])
        self.assertEqual((r["delta"],r["lo"],r["hi"]),(0,0,0))
