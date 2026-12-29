import unittest
from research.baseline import INPUT,NET
from research.phase28.audit import score,summarize
from research.phase28.core import geometry,features,flags


class DualTests(unittest.TestCase):
    def test_internal_continuation_and_conflict(self):
        for j in ("J1","J2"):
            lanes,foes = geometry(INPUT/NET,j)
            self.assertEqual(lanes[f":{j}_14_0"],8)
            self.assertEqual(features({f":{j}_5_0=a":10,f":{j}_10_0=b":30},lanes,foes),(10,10))
            self.assertEqual(features({f":{j}_4_0=a":30,f":{j}_4_0=b":40},lanes,foes),(0,0))

    def test_same_pair(self):
        self.assertEqual(features({"a=x":12,"b=y":17,"c=z":42},
                         {"a":0,"b":1,"c":2},{(0,1),(1,0)}),(12,0))

    def test_timing(self):
        self.assertEqual(score([10,40,90,100],100)["lead"],60)
        self.assertIsNone(score([39,100,101],100)["lead"])
        self.assertIsNone(score([50],None)["lead"])

    def test_signal_continuity(self):
        self.assertTrue(flags(0,0,0,6,10,30,10,10,10)["across_green"])
        self.assertFalse(flags(0,0,0,7,10,30,10,10,10)["across_green"])
        self.assertFalse(flags(0,0,0,7,9,30,10,10,10)["persistent"])

    def test_no_double_count(self):
        rows = [dict(trace=1,light=j,outcome="clear",onset=None,rule="stays",
                     mode="continuous",seconds=12) for j in ("J1","J2")]
        result = next(summarize(rows))
        self.assertEqual((result["cleared"],result["false_runs"]),(1,1))
