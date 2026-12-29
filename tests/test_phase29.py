import unittest
from research.phase29.collect import timetable
from research.phase29.audit import paired,summary


class TimingTests(unittest.TestCase):
    def test_alignment(self):
        ages = {"J1":1,"J2":30}
        self.assertEqual(timetable(ages,"J2","coordinate"),{"J1":29,"J2":29})
        self.assertEqual(timetable(ages,"J2","early"),{"J1":29,"J2":0})
        self.assertEqual(timetable(ages,"J2","extend"),{"J2":30})

    def test_cap(self):
        ages = {"J1":48,"J2":34}
        self.assertEqual(timetable(ages,"J1","extend"),{"J1":12})
        self.assertEqual(timetable(ages,"J1","early"),dict.fromkeys(ages,0))

    def test_invalid(self):
        for a,b in [(29,15),(60,30),(30,-1),(30,61)]:
            with self.assertRaises(ValueError):
                timetable({"J1":a,"J2":b},"J1","extend")
        with self.assertRaises(ValueError):
            timetable({"J1":50,"J2":1},"J1","coordinate")

    def test_sampling(self):
        self.assertEqual(paired([]),(None,None,None))
        self.assertEqual(paired([0,0,0]),(0,0,0))
        self.assertEqual(paired([-3,1]),paired([-3,1]))
        self.assertEqual(paired([-3,1])[0],-1)

    def test_missing_comparison(self):
        with self.assertRaises(ValueError):
            list(summary([]))
