import unittest
from research.phase37.collect import decision,ARMS,regime,TRACES


class Online(unittest.TestCase):
    def test_schedule(self):
        for d in ARMS:
            self.assertEqual([decision(1,t,d) for t in range(d)], [0]*d)
            self.assertEqual(decision(0,d,d),1)
            for a in (0,1):
                self.assertEqual(decision(a,d+1,d),a)

    def test_mix(self):
        self.assertEqual([regime(t) for t in TRACES],["surge"]*60+["directional"]*12+["light"]*8)

    def test_pending_boundary(self):
        from research.phase37.pending import pending
        due = dict(a=2,b=3,c=4,d=5)
        self.assertEqual(pending(due,dict(a=3,b=5),5),{"b","c"})

    def test_wait_censor(self):
        from research.phase37.audit import waits
        x = waits(dict(a=2,b=4),dict(a=5),10)
        self.assertEqual(x["entry_wait"],4.5)
        self.assertEqual(x["pending_seconds"],6)
