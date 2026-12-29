import unittest
from research.phase42.pilot import seconds,Capped,Request
from research.signals import Signal


class Matched(unittest.TestCase):
    def test_bins(self):
        self.assertEqual([seconds(x) for x in (-1/3,0,7/3,8/3,5,16/3)],[0,5,5,10,10,15])
        self.assertEqual([seconds(x,True) for x in (-1/3,0,1)],[0,15,15])

    def test_cap(self):
        adapter = Capped()
        adapter.policy_name = "step5"
        adapter.groups = {("J1",0):{"a":["c"]},("J1",2):{"b":["c"]}}
        def request(age):
            return adapter.act("J1",Signal(0,age),dict(a=0,b=3,c=0),{},None)
        self.assertEqual([request(i) for i in (29,30,31,35,45)],
            [Request.HOLD,Request.SWITCH,Request.HOLD,Request.SWITCH,Request.SWITCH])
        adapter.policy_name = "cap45"
        self.assertEqual(request(31),Request.SWITCH)

    def test_external_pressure(self):
        from research.phase42.audit import pressure
        groups = {("J1",0):{"a":["d","e","f"]},("J1",2):{"b":["g","h","i"]}}
        q = dict(a="5",b="3",d="9")
        self.assertEqual(pressure(q,groups,"J1",0),-3)
        self.assertEqual(pressure(q,groups,"J1",2),3)

    def test_actual_commitment(self):
        from research.phase40.audit import verify
        for idx,d in enumerate((0,5,10,15)):
            rows = []
            for t in range(d+3):
                rows.extend([dict(t=t,light="J1",age_before=str(30+t),legal="hold|switch" if t<=d else "",
                    actual=int(t>=d),applied="hold" if t<d else "switch"),dict(age_before="0")])
            verify(rows,[dict(t=0,light="J1",phase=0,index=idx)],d+3)
