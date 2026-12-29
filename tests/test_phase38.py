import unittest
from research.phase38.diagnose import rules,flow,conflict
from research.phase38.locks import streak


class Diagnostic(unittest.TestCase):
    def test_past_only(self):
        geo = ({"a":0,"b":1},{(0,1),(1,0)})
        rows = [dict(occupants="a=1 b=2",flow=0)]*30+[dict(occupants="",flow=3)]
        self.assertEqual(conflict(rows,30,geo),(30,30))
        self.assertEqual(flow(rows,30,1),3)
        self.assertEqual(conflict(rows,31,geo),(0,0))

    def test_joint_rule(self):
        for down,gap,long,answer in ((18,10,10,True),(17,10,10,False),(18,9,10,False),(18,10,9,False)):
            self.assertEqual(rules(dict(down=down,gap=gap,long=long))["both"],answer)

    def test_contiguous(self):
        rows = [dict(occupants=x) for x in ("a=1","a=12","a=1","a=1")]
        self.assertEqual(streak(rows,"a=1"),3)
