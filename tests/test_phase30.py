import unittest
from research.phase30.match import eligible,distance,stage
from research.phase30.collect import close
from research.phase30.audit import contrast,summary,FIELDS


class TimingControls(unittest.TestCase):
    def setUp(self):
        self.target = dict(t=600,phase=2,age=30,other=0,partner=10,local=80,
                           downstream=18,total=150,stage=1)

    def test_exclude_illegal_phase(self):
        x = self.target
        self.assertTrue(eligible(x,x))
        for delta in (dict(phase=0),dict(age=29),dict(other=3),dict(age=60),
                      dict(age=45,partner=1)):
            self.assertFalse(eligible(x,dict(x,**delta)))

    def test_balance(self):
        x = self.target
        self.assertEqual(distance(x,x),0)
        self.assertTrue(close(x,dict(x,t=800,local=100)))
        self.assertFalse(close(x,dict(x,local=101)))
        self.assertFalse(close(x,dict(x,stage=2)))
        self.assertEqual(distance(x,dict(x,partner=20)),1)
        self.assertEqual([stage(t) for t in (374,375,1124,1125,1499,1500)],[0,1,1,2,2,3])

    def test_censoring_and_direction(self):
        a = dict(trace=1,arm="early",light="J1",scheduled=1400,failed_base=False,
                 panel="first",t=100,changed=True,new_J1=100,new_J2=120,base_J1=110,base_J2=120)
        for k in FIELDS:
            a[k] = a["base_"+k] = 0
        b = dict(a,panel="match1",mean_delay_s=None,unfinished=75,burden=72)
        result = contrast(a,b,True)
        self.assertIsNone(result["difference_mean_delay_s"])
        self.assertEqual(result["difference_burden"],-72)
        self.assertEqual(result["warning_shift_J1"],-10)
        with self.assertRaises(ValueError):
            contrast(a,dict(b,trace=2),True)

    def test_do_not_count_repeated_failure_controls_as_traces(self):
        with self.assertRaises(ValueError):
            list(summary([dict(panel="match2",arm="early")]*42))
