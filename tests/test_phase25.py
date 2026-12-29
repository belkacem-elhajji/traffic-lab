import unittest
from research.phase25.audit import account,service
from research.phase25.probe import Shift,Request


class DiagnosisTests(unittest.TestCase):
    def test_pending_and_active(self):
        self.assertEqual(account({1,2,3},{1,2},{1}),dict(arrived=1,on_road=1,pending=1))
        with self.assertRaises(ValueError):
            account({1,2},{1},{2})

    def test_permissive_and_missing_green(self):
        rows = [dict(t=i,state=x+"r"*11) for i,x in enumerate("GrrgyrG")]
        a,b = list(service(rows,1))[:2]
        self.assertEqual((a["green_s"],a["green_starts"],a["max_without_green"]),(2,2,2))
        self.assertEqual((b["green_s"],b["max_without_green"]),(0,6))
        with self.assertRaises(ValueError):
            list(service(rows[1:],1))

    def test_single_junction_extension(self):
        probe = Shift.__new__(Shift)
        probe.start_at,probe.extra = 5,2
        probe.plan = {(i,j):Request.SWITCH for i in range(4,8) for j in ("J1","J2")}
        for i in range(4,8):
            probe.t = i
            self.assertEqual(probe.act("J1",None,None,None,None),
                             Request.HOLD if i in (5,6) else Request.SWITCH)
            self.assertEqual(probe.act("J2",None,None,None,None),Request.SWITCH)
