import unittest
from research.phase44.pilot import eligible


class Guard(unittest.TestCase):
    def test_domain(self):
        rows = [{"E0_0":12,"-E2_0":0,"-E3_0":0} for _ in range(120)]
        self.assertTrue(eligible(rows,120,0))
        self.assertFalse(eligible(rows,119,-120))
        self.assertFalse(eligible(rows,120,1))
        rows[0]["E0_0"] = 11
        self.assertFalse(eligible(rows,120,0))
        rows[0]["E0_0"] = 12
        for lane in ("-E2_0","-E3_0"):
            rows[-1][lane] = 1
            self.assertFalse(eligible(rows,120,0))
            rows[-1][lane] = 0
            self.assertFalse(eligible([dict(q,**{lane:6}) for q in rows[:-1]]+rows[-1:],120,0))

    def test_selective_override(self):
        from unittest.mock import patch
        from research.phase44.pilot import Trial,prior,Request
        from research.signals import Signal
        trial = Trial.__new__(Trial)
        trial.kind = "guard"
        trial.t = 200
        trial.qhistory = [{"E0_0":15,"-E2_0":0,"-E3_0":0}]*120
        trial.active = {"J1":dict(index=2,pressure_index=0)}
        with patch.object(prior.Committed,"act",return_value=Request.HOLD):
            for j,h in (("J2",0),("J1",2)):
                self.assertEqual(trial.act(j,Signal(h,30),{},{},None),Request.HOLD)
            self.assertEqual(trial.act("J1",Signal(0,30),{},{},None),Request.SWITCH)
            self.assertEqual(trial.last,200)
            self.assertEqual(trial.active["J1"]["index"],0)
