import unittest
from research.phase26.collect import update
from research.phase26.audit import onset,rules,summarize
from research.phase26.overlap import screen


class WarningTests(unittest.TestCase):
    def test_lane_change_resets_duration(self):
        self.assertEqual(update({("a","v"):8,("a","w"):3},[("b","v"),("a","w")]),
                         {("b","v"):1,("a","w"):4})

    def test_retrospective_onset(self):
        rows = [dict(t=i+1,occupants=x) for i,x in enumerate(("a b c","a b","a b c d","a b c"))]
        self.assertEqual(onset(rows),3)

    def test_gap_requires_green(self):
        self.assertFalse(rules(80,20,20,1,16,30,20,0)["no_flow"])
        self.assertTrue(rules(80,20,15,2,15,30,20,0)["no_flow"])
        self.assertFalse(rules(80,20,30,2,30,31,30,29)["persistent"])

    def test_legal_vs_continuous(self):
        rows = [dict(rule="x",first=1510,legal=1644,trace=1408,unfinished=868),
                dict(rule="x",first=1550,legal=None,trace=1411,unfinished=0)]
        a,b = summarize(rows,1616)
        self.assertEqual((a["lead"],a["false_runs"]),(106,1))
        self.assertEqual((b["lead"],b["false_runs"]),(-28,0))

    def test_run_not_seconds(self):
        x = dict(trace="1414",policy="reference",action="1",q=70,t=12)
        self.assertEqual(screen([x,dict(x,t=13)],{"q":70})["false_runs"],1)
