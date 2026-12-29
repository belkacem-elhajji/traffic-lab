import unittest

from research.ddqn import GAMMA, Transition
from research.phase8.pilot import windows


def make(durations, terminal):
    return [Transition((i,), i%2, -float(i+1), n,
                       None if terminal and i == len(durations)-1 else (i+1,))
            for i,n in enumerate(durations)]


class Windows(unittest.TestCase):
    def test_exact(self):
        raw = make([33,34,33,20,1], False)
        result = list(windows(raw))
        self.assertEqual(len(result), 1)
        self.assertEqual(result[0].seconds, 120)
        self.assertEqual(result[0].successor, (4,))
        self.assertAlmostEqual(result[0].reward, -1-2*GAMMA**33-3*GAMMA**67-4*GAMMA**100)

    def test_overshoot_and_overlap(self):
        raw = make([1,33,33,33,33], False)
        a,b = windows(raw)
        self.assertEqual((a.seconds,b.seconds), (133,132))
        self.assertEqual((b.state,b.action), ((1,),1))
        self.assertIsNotNone(b.successor)

    def test_no_reset_leak(self):
        raw = make([1,33], True)*2
        r = list(windows(raw))
        self.assertEqual([x.seconds for x in r], [34,33,34,33])
        self.assertTrue(all(x.successor is None for x in r))
        self.assertEqual(list(windows(make([1,33], False))), [])

    def test_equivalent_to_one_decision(self):
        raw = make([33,1,1,34,33], True)
        self.assertEqual(list(windows(raw, 1)), raw)
        with self.assertRaises(ValueError):
            list(windows(raw, 0))

    def test_return_against_direct_one_second_sum(self):
        raw = []
        values = []
        for i, n in enumerate((33, 1, 34, 33, 33, 1)):
            rewards = [-(t+i)/100 for t in range(n)]
            raw.append(Transition((i,), i%2, sum(GAMMA**t*r for t,r in enumerate(rewards)),
                                  n, (i+1,)))
            values.extend(rewards)
        step = next(windows(raw))
        self.assertEqual(step.seconds, 134)
        self.assertAlmostEqual(step.reward, sum(GAMMA**t*r for t,r in enumerate(values[:134])))
