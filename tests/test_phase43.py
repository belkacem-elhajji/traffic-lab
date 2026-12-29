import unittest
from research.phase43.pilot import correct


class Override(unittest.TestCase):
    def test_domain(self):
        for j in ("J1","J2"):
            for h in (0,2):
                for i in range(4):
                    self.assertEqual(correct(j,h,-1/3,i),0 if j=="J1" and h==0 else i)
                    for tie_or_more in (-1e-14,0,1/3):
                        self.assertEqual(correct(j,h,tie_or_more,i),i)

    def test_paired(self):
        import numpy as np
        from research.phase43.report import stats
        r = stats(np.full((5,8),3.))
        self.assertEqual((r["lo"],r["diff"],r["hi"],r["higher"]),(3,3,3,40))

    def test_active_hold_cancellation(self):
        from research.phase43.pilot import Trial,prior,Request
        from research.signals import Signal
        from unittest.mock import patch
        trial = Trial.__new__(Trial)
        trial.kind = "target"
        trial.active = {"J1":dict(index=3,model_index=3,state=[0.]*16+[-.05])}
        with patch.object(prior.Committed,"act",return_value=Request.HOLD):
            self.assertEqual(trial.act("J1",Signal(0,30),{},{},None),Request.SWITCH)
            self.assertEqual(trial.active["J1"]["index"],0)

    def test_matched_vehicle_censoring(self):
        from research.phase43.vehicles import differences
        r = differences(dict(a=2,b=1,c=8),dict(a=70,b=None,c=2))
        self.assertEqual((r["n"],r["both"],r["over60"],r["mean"]),(3,2,1,31))
