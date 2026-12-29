import unittest
from research.phase31.calibrate import alert,score,target
from research.phase31.collect import eligible
from research.phase31.audit import expected,contrasts,FIELDS


class ProspectiveTests(unittest.TestCase):
    def test_equal_budget(self):
        self.assertTrue(eligible(2100,30,1,None))
        self.assertFalse(eligible(2101,30,1,None))
        self.assertFalse(eligible(1200,31,1,None))
        self.assertFalse(eligible(1200,30,0,None))
        self.assertFalse(eligible(1200,30,1,{"light":"J2"}))

    def test_only_first_opportunity(self):
        events = [(30,"J1",20,True),(30,"J2",36,False),(96,"J1",40,True)]
        self.assertIsNone(expected(events,"original",34))
        self.assertEqual(expected(events,"traffic",34),(30,"J2"))
        self.assertEqual(expected(events,"warning",34),(30,"J1"))
        self.assertIsNone(expected(events,"traffic",41))

    def test_pressure_direction(self):
        groups = {("J1",0):{"a":["x","y","z"]},("J1",2):{"b":["y","z","w"]}}
        q = dict(a=18,b=5,x=5)
        self.assertEqual(score(groups,"J1",0,q),34)
        self.assertEqual(score(groups,"J1",2,q),-34)
        q["x"] += 1
        self.assertEqual(score(groups,"J1",0,q),33)

    def test_calibration_counts_only(self):
        self.assertEqual(target([1,4,4,5],3),4)
        self.assertEqual(target([1,4,4,5],2),5)

    def test_conflict_requires_both_durations(self):
        geo = ({"a":0,"b":1},{(0,1),(1,0)})
        row = dict(gap=10,dwell={"a=v":30,"b=w":10})
        self.assertTrue(alert(row,geo))
        self.assertFalse(alert(dict(row,gap=9),geo))
        self.assertFalse(alert(dict(row,dwell={"a=v":29,"b=w":12}),geo))

    def test_timeout_remains_in_all_trace_comparison(self):
        base = dict.fromkeys(FIELDS,0)
        base.update(trigger=0,failed=0,gridlock=0,completion_pct=100)
        bad = dict(base,mean_delay_s=None,burden=500,failed=1,gridlock=1)
        group = [dict(original=base,warning=bad,traffic=base),dict(original=base,warning=base,traffic=base)]
        rows = {r["metric"]:r for r in contrasts(group)
                if r["new"]=="warning" and r["reference"]=="original" and r["scope"]=="all"}
        self.assertEqual(rows["burden"]["n"],2)
        self.assertEqual(rows["burden"]["difference"],250)
        self.assertEqual(rows["mean_delay_s"]["n"],1)
        self.assertEqual(rows["failed"]["higher"],1)
