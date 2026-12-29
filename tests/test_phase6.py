import time
import unittest

import torch

from research.baseline import INPUT, ROUTES
from research.ddqn import DIM, Transition
from research.phase6.pilot import Trial, optimize, exploration, STEPS
from research.train import Pair, weights


class TargetComparison(unittest.TestCase):
    def test_schedule(self):
        self.assertEqual(STEPS*15, 2250)
        self.assertEqual(exploration(14), 1)
        self.assertEqual(exploration(15), .8)
        self.assertAlmostEqual(exploration(27), .05)
        self.assertEqual(exploration(29), .05)

    def test_copy_boundaries(self):
        torch.set_num_threads(1)
        for period, before, expected in [(250, 249, [250]), (1000, 249, []),
                                         (250, 999, [1000]), (1000, 999, [1000])]:
            a = Pair(11).agents["J1"]
            a.updates = before
            a.replay.extend([Transition((0.,)*DIM, 0, -1., 1, None)]*2048)
            row = optimize(a, period, 2, time.monotonic()+30)
            self.assertEqual(row["copies"], expected)
            with self.assertRaises(TimeoutError):
                optimize(a, period, 1, 0)

    def test_matched_randomness(self):
        stream = []
        for period in (250, 1000):
            p = Pair(23)
            trial = Trial(INPUT/ROUTES, p, "train", 16, period)
            trial.init_agents()
            before = p.agents["J1"].rng.getstate()
            actions = [trial.choose("J1", (0.,)*DIM, None) for _ in range(50)]
            self.assertEqual(before, p.agents["J1"].rng.getstate())
            stream.append((actions, trial.random_count))
        self.assertEqual(stream[0], stream[1])

    def test_validation_no_exploration(self):
        p = Pair(37)
        trial = Trial(INPUT/ROUTES, p, "validation", 0, 250)
        trial.init_agents()
        trial.choose("J2", (0.,)*DIM, None)
        self.assertEqual(trial.eps, 0)
        self.assertEqual(trial.random_count["J2"], 0)
        self.assertEqual(weights(p.agents["J2"]), p.initial["J2"])
