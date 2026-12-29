import unittest
from research.phase27.collect import warning
from research.phase27.audit import classify,interval,timing


class PassiveTests(unittest.TestCase):
    def test_exact_gate(self):
        x = [2,30,80,18,10,30,10]
        self.assertTrue(warning(*x))
        for i in range(len(x)):
            y = x.copy()
            y[i] -= 1
            self.assertFalse(warning(*y))
        self.assertFalse(warning(2,31,*x[2:]))

    def test_persistent_only(self):
        rows = [dict(gap=i,occupants=s) for i,s in enumerate(("a","a b","a b c","a b","a b d"),1)]
        self.assertEqual(classify(rows,1,1,3),("gridlock",2))
        self.assertEqual(classify(rows,1,2,3),("other_timeout",None))
        self.assertEqual(classify(rows,0,1,3),("clear",None))
        rows[-1]["occupants"] = "a"
        self.assertEqual(classify(rows,1,1,3),("other_timeout",None))

    def test_no_positive_denominator(self):
        self.assertIsNone(interval(0,0))
        lo,hi = interval(2,59)
        self.assertLess(lo,.05)
        self.assertGreater(hi,.05)

    def test_timely(self):
        self.assertEqual(timing([40,90,100],100),60)
        self.assertIsNone(timing([39,100,101],100))
        self.assertIsNone(timing([40],None))

    def test_known_cases(self):
        self.assertTrue(warning(2,30,80,18,10,30,10))
        self.assertFalse(warning(2,30,71,17,20,30,29))
        self.assertFalse(warning(0,30,102,8,27,63,62))
