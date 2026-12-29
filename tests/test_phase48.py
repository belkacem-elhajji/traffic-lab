import unittest
from research.phase48.probe import project,swap,eta,a
from research.phase48.report import common
from research.phase48.audit import score


class Comparison(unittest.TestCase):
    def test_alignment(self):
        x = list(range(len(a.FIELDS)))
        self.assertEqual(len(project(x)),len(a.old.FIELDS))
        self.assertEqual([a.FIELDS[k] for k in project(x)],a.old.FIELDS)

    def test_swap(self):
        x = [0.]*len(a.FIELDS)
        x[0] = x[4*a.WIDTH] = .25
        g = {("J1",0):["-E2_0","-E3_0"],("J1",2):["-E1_0","E0_0"]}
        high,low = swap(dict(light="J1",phase=0,state=x),g)
        self.assertEqual((high[0],low[0],low[3*a.WIDTH],low[4*a.WIDTH]),(.25,0,.25,-.25))

    def test_eta(self):
        x = [0.]*len(a.FIELDS)
        x[5] = .1
        near,far = eta(x)
        self.assertEqual((near[4],far[7]),(.1,.1))
        self.assertEqual(project(near),project(far))

    def test_common(self):
        self.assertEqual(common([dict(trace=t,failed=f) for t,f in [(1,0),(1,1),(2,0)]]),[2])

    def test_censoring(self):
        from research.demand import ORIGINS
        due = {k:(1,k) for k in ORIGINS}
        m = dict(arrived=0,departed=0,unfinished=len(due),arrived_at_horizon=0)
        network = score(m,[],due)[0]
        self.assertEqual((network["delay"],network["entry"],network["burden"]),(None,5999,5999))
