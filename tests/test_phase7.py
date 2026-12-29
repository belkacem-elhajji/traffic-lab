import unittest

from research.phase7.toy import toy, duration
from research.phase7.branches import eligible
from research.signals import Request


class Duration(unittest.TestCase):
    def test_clock(self):
        for age in range(30, 60):
            self.assertEqual(duration(age, Request.SWITCH), 33)
            self.assertEqual(duration(age, Request.HOLD), 34 if age == 59 else 1)

    def test_exact_tail_matches_elapsed_time(self):
        for row in toy():
            self.assertAlmostEqual(row["exact_tail"], row["equal_time"], places=10)

    def test_optimistic_tail_bias(self):
        constant, late, red = toy()[:3]
        self.assertAlmostEqual(constant["exact_tail"], 0)
        self.assertLess(constant["zero_tail"], 0)
        self.assertGreater(late["zero_tail"], 0)
        self.assertLess(red["zero_tail"], 0)
        self.assertGreater(red["exact_tail"], 0)

    def test_intervention(self):
        state = [0.]*15
        state[12] = 1.
        state[6] = .125
        self.assertTrue(eligible(375, state, 0))
        self.assertFalse(eligible(374, state, 0))
        self.assertFalse(eligible(375, state, 1))
        state[-1] = 29/30
        self.assertFalse(eligible(375, state, 0))

    def test_multi_step_uses_elapsed_discount_and_stops_at_terminal(self):
        from research.ddqn import GAMMA
        from research.phase7.lookahead import accumulated
        rows = [dict(seconds=1, reward=-1., successor=[1.]),
                dict(seconds=33, reward=-2., successor=[2.]),
                dict(seconds=4, reward=-3., successor=None)]
        self.assertEqual(accumulated(rows, 1), (1, -1., [1.]))
        self.assertEqual(accumulated(rows, 33), (34, -1.-2*GAMMA, [2.]))
        n, reward, state = accumulated(rows, 60)
        self.assertEqual(n, 38)
        self.assertAlmostEqual(reward, -1.-2*GAMMA-3*GAMMA**34)
        self.assertIsNone(state)
        with self.assertRaises(ValueError):
            accumulated(rows[:1], 60)
