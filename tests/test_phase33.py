import unittest
from research.phase33.pilot import full_episode,study,cal


class LateGateTests(unittest.TestCase):
    def test_late_eligibility(self):
        for t in (2141,2637):
            self.assertFalse(study.eligible(t,30,1,None))
            with full_episode():
                self.assertTrue(study.eligible(t,30,1,None))
                self.assertFalse(study.eligible(t,30,0,None))
                self.assertFalse(study.eligible(t,29,1,None))
                self.assertFalse(study.eligible(t,30,1,{"t":900}))
            self.assertEqual(cal.END,2100)

    def test_restore_on_error(self):
        with self.assertRaises(RuntimeError):
            with full_episode():
                raise RuntimeError("interrupted")
        self.assertEqual(cal.END,2100)
