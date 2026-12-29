import unittest
from research.phase39.diagnose import label,starts,evaluate,alarms
from research.phase39.match import match


class Warning(unittest.TestCase):
    def test_pair_precedes_last_joiner(self):
        rows = [dict(occupants=x) for x in ["a=x"]*3+["a=x b=y"]*5+["a=x b=y c=z"]*300]
        self.assertEqual(label(rows,({"a":0,"b":1,"c":2},{(0,1),(1,0)})),(4,1))

    def test_window_mask(self):
        rows = [dict(legal=False)]*201
        rows[170] = dict(legal=True,action="switch")
        r = evaluate(rows,rows,{79,80,170,171},200)
        self.assertEqual((r["lead"],r["legal_lead"],r["near"]),(120,30,None))
        self.assertEqual(starts([1,2,4,5]),[1,4])

    def test_peer(self):
        a = dict(phase=2,gap=0,age=30,overlap=0,long=0,down=19,exits30=2,previous30=3)
        f = alarms(a,dict(a,gap=10,long=10,overlap=10))
        self.assertTrue(f["peer_persistent"] and f["slowing"])
        self.assertFalse(f["persistent"])

    def test_match(self):
        a = dict(panel="37",phase="2",light="J1",regime="surge",onset="1300",age="8",trace="1")
        self.assertEqual(match(a,[dict(a,age="10"),a,dict(a,trace="2",onset="1601")]),[a])

    def test_expiry(self):
        from research.phase39.diagnose import remember
        self.assertEqual(remember([3,5],10,2),[3,4,5,6,7])
        self.assertEqual(remember([],10),[])
