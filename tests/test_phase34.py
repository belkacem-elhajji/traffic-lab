import unittest
from research.phase34.collect import regime,TRACES,study,full_episode
from research.phase34.audit import report,effects,FIELDS


def case(failed=0,late=False,delay=5.):
    return dict(dict.fromkeys(FIELDS,0),failed=failed,late=late,regime="surge",gridlock=failed,
                mean_delay_s=None if failed else delay,burden=1000 if failed else delay+40)


class CutoffTests(unittest.TestCase):
    def test_grid(self):
        for name,n in (("surge",60),("directional",12),("light",8)):
            self.assertEqual(sum(regime(t)==name for t in TRACES),n)
        for t in (1899,1980,3000):
            with self.assertRaises(ValueError):
                regime(t)

    def test_only_eligibility_changes(self):
        self.assertTrue(study.eligible(2100,30,1,None))
        self.assertFalse(study.eligible(2101,30,1,None))
        with full_episode():
            self.assertTrue(study.eligible(2101,30,1,None))
            self.assertFalse(study.eligible(2101,30,1,{"t":2100}))
            self.assertFalse(study.eligible(2101,29,1,None))
            self.assertFalse(study.eligible(2101,30,0,None))

    def test_failed_outcomes(self):
        rows = [(case(1),case(0,True)),(case(0),case(1,True)),(case(1),case(1))]
        x = effects(rows)
        self.assertEqual((x["rescued"],x["new_timeout"],x["both_timeout"]),(1,1,1))
        self.assertEqual(x["exact_p"],1)
        self.assertEqual(effects([(case(1),case())]*6)["exact_p"],.03125)

    def test_late_subset_and_censoring(self):
        rows = [(case(),case()),(case(),case(0,True,9.)),(case(),case(1,True))]
        data = {(r["group"],r["metric"]):r for r in report(rows)}
        self.assertEqual(data["all","mean_delay_s"]["n"],2)
        self.assertEqual(data["late","mean_delay_s"]["difference"],4)
        self.assertEqual(data["all","burden"]["n"],3)
        self.assertEqual(data["late","failed"]["higher"],1)
        self.assertNotIn(("light","burden"),data)
