from pathlib import Path
import tempfile
import unittest

import torch

from research.baseline import INPUT, ROUTES
from research.ddqn import Transition, DIM
from research.demand import generate
from research.train import Episode, Pair, epsilon, weights


class Training(unittest.TestCase):
    def test_splits(self):
        with tempfile.TemporaryDirectory() as d:
            for seed, split in [(1000, "validation"), (2000, "train"), (3000, "test")]:
                with self.assertRaises(ValueError):
                    generate(Path(d), "light", seed, split)

    def test_schedule(self):
        self.assertEqual(epsilon(0), 1)
        self.assertAlmostEqual(epsilon(10000), .525)
        self.assertAlmostEqual(epsilon(20000), .05)
        self.assertEqual(epsilon(30000), .05)

    def test_optimization_and_resume(self):
        torch.set_num_threads(1)
        pair = Pair(11)
        a = pair.agents["J1"]
        self.assertNotEqual(weights(a), weights(pair.agents["J2"]))
        ep = Episode(INPUT/ROUTES, pair, True)
        ep.init_agents()
        for n in range(2048):
            ep.remember("J1", Transition((n%7/10,)*DIM, n%2, -.3, 1, None))
        self.assertNotEqual(weights(a), pair.initial["J1"])
        self.assertEqual(a.updates, 1)
        with tempfile.TemporaryDirectory() as d:
            file = pair.checkpoint(Path(d), 10, "example")
            other, n = Pair.restore(file, "example")
            self.assertEqual(n, 10)
            b = other.agents["J1"]
            self.assertEqual(a.update(), b.update())
            self.assertEqual(weights(a), weights(b))
            with self.assertRaises(ValueError):
                Pair.restore(file, "wrong")

    def test_frozen(self):
        pair = Pair(11)
        ep = Episode(INPUT/ROUTES, pair, False)
        ep.init_agents()
        a = pair.agents["J1"]
        rng = a.rng.getstate()
        state = (0.,)*DIM
        ep.choose("J1", state, None)
        ep.remember("J1", Transition(state, 1, -1., 1, None))
        self.assertEqual(a.rng.getstate(), rng)
        self.assertEqual(len(a.replay), 0)
        self.assertEqual(a.updates, 0)

    def test_only_recognized_cutoff_can_continue(self):
        from research.train import timeout_only
        r = dict(end_s=6000, unfinished=1, arrived=1, finished=1, scheduled=2,
                 unserved_ids=["x"], error="incomplete service", teleports=0, collision_samples=0)
        self.assertTrue(timeout_only(r))
        for key in ("teleports", "collision_samples", "end_s", "scheduled"):
            self.assertFalse(timeout_only(dict(r, **{key: 10})))
