import unittest
from collections import Counter
from research.phase24.collect import target,eligible
from research.phase24.loader import fold
from research.phase24.compare import match,calibration
from research.phase23.core import CONFIG


class ExpansionTests(unittest.TestCase):
    def test_schedule(self):
        for j in ("J1","J2"):
            self.assertEqual(Counter(target(i,j)["start"] for i in range(0,30,3)),{400:5,1420:5})
        for i in range(0,30,3):
            self.assertNotEqual(target(i,"J1")["start"],target(i,"J2")["start"])
        with self.assertRaises(ValueError):
            target(30,"J1")

    def test_eligibility(self):
        x = [.125,0,0,0,0,0,.125,0,0,0,0,0,1,0,0]
        self.assertTrue(eligible(900,x,target(1,"J2")))
        x[6] = 0
        self.assertFalse(eligible(900,x,target(1,"J2")))
        self.assertTrue(eligible(1150,x,target(1,"J2")))
        self.assertFalse(eligible(1400,x,target(1,"J2")))
        x[0] = 0
        self.assertFalse(eligible(1439,x,target(0,"J1")))
        self.assertTrue(eligible(1440,x,target(0,"J1")))

    def test_trace_blocks(self):
        for offset in range(3):
            self.assertEqual(Counter(fold(i) for i in range(1400+offset,1430,3)),dict.fromkeys(range(5),2))
        with self.assertRaises(ValueError):
            fold(3000)

    def test_cross_policy(self):
        x = dict(policy="reference",trace=1400,regime="light",spec={},anchor={"t":430},history=[{},{}])
        y = dict(x,policy="alternative")
        match(x,y)
        for changed in (dict(anchor={"t":431}),dict(history=[{}]),dict(policy="reference")):
            with self.assertRaises(ValueError):
                match(x,dict(y,**changed))

    def test_global_scale(self):
        w = {k:dict(reward=-2 if k=="original" else -6,terminal=True) for k in CONFIG}
        rows = [dict(light=j,branches=[dict(windows=w)]*2) for j in ("J1","J2")]
        results = list(calibration(rows,"sample"))
        self.assertEqual(results[1]["terminal"],4)
        self.assertEqual(results[1]["divisor"],3)
