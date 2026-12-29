import unittest
from research.phase36.audit import DURATIONS,verify_action,summarize


class MatchedDurationTests(unittest.TestCase):
    def test_exact_durations_and_yellow(self):
        for d in DURATIONS:
            rows = []
            for t in range(d+4):
                applied = "hold" if t<d else ("forced_switch" if d==30 else "switch")
                rows.extend([{},dict(light="J2",t=t,age_before=30+t,applied=applied,
                                     actual=1 if d<=t<d+3 else 0)])
            verify_action(rows,0,"J2",d)
            rows[2*(d+2)+1]["actual"] = 0
            with self.assertRaises(ValueError):
                verify_action(rows,0,"J2",d)

    def test_censored_scores(self):
        def row(f):
            v = None if f else 5
            return dict(focus=False,failed=f,gridlock=f,unfinished=10*f,mean_delay_s=v,
                p95_delay_s=v,worst_origin_mean_s=v,entry_wait=1,burden=100 if f else 5,
                mean_stopped_s=v)
        groups = [[row(d==0) for d in DURATIONS],[row(d==30) for d in DURATIONS],
                  [row(False) for d in DURATIONS]]
        result = {(x["scope"],x["duration"]):x for x in summarize(groups)}
        self.assertEqual(result["all",5]["rescued"],1)
        self.assertEqual(result["all",30]["harmed"],1)
        self.assertEqual(result["all",30]["mean_delay_s_n"],1)
        self.assertEqual(result["all",30]["burden_n"],3)
        self.assertEqual(result["common",5]["n"],1)
