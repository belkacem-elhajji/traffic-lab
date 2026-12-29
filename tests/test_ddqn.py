import tempfile
import unittest
from pathlib import Path
import torch

from research.baseline import INPUT, NET, ROUTES, digest
from research.checkpoints import load_copy
from research.ddqn import Agent, DIM, GAMMA, Interval, encode, targets
from research.evaluate import observed_lanes
from research.preflight import Adapter, cost
from research.signals import Signal, Request, validate_network


class LearningDesign(unittest.TestCase):
    def setUp(self):
        self.groups = validate_network(INPUT / NET)
        self.zero = dict.fromkeys(observed_lanes(self.groups), 0)

    def test_feature_order(self):
        q = dict(self.zero, E1_0=6, E0_0=8)
        x = encode("J1", Signal(2, 45), self.groups, q, q)
        self.assertEqual(len(x), DIM)
        self.assertEqual(x[:3], (0., 0., .05))
        self.assertEqual(x[9:], (.2, .2, .05, 0., 1., .5))

    def test_selection_is_online_evaluation_is_target(self):
        y = targets(torch.tensor([1., 2., 3.]), torch.tensor([1, 34, 1]),
                    torch.tensor([False, False, True]),
                    torch.tensor([[2., 3.], [3., 1.], [9., 7.]]),
                    torch.tensor([[12., 4.], [2., 8.], [5., 8.]]))
        torch.testing.assert_close(y, torch.tensor([1+GAMMA*4, 2+GAMMA**34*2, 3.]))

    def test_interval_discount_and_terminal(self):
        window = Interval((0.,)*DIM, 1)
        for reward in (-1, -2, -3):
            window.add(reward)
        step = window.close(None)
        self.assertEqual(step.seconds, 3)
        self.assertAlmostEqual(step.reward, -1-2*GAMMA-3*GAMMA**2)
        self.assertIsNone(step.successor)

    def test_mask_and_truncation(self):
        with tempfile.TemporaryDirectory() as d:
            adapter = Adapter(INPUT / ROUTES, True)
            adapter.start(None, Path(d), self.groups)
            for phase, age in [(0, 29), (1, 2), (2, 60)]:
                clock = Signal(phase, age)
                with self.assertRaises(ValueError):
                    encode("J1", clock, self.groups, self.zero, self.zero)
                request = adapter.act("J1", clock, self.zero, self.zero, Request.SWITCH)
                self.assertEqual(request == Request.SWITCH, age == 60)
                self.assertFalse(adapter.open)
            for age in (30, 31):
                adapter.act("J1", Signal(0, age), self.zero, self.zero, Request.HOLD)
                adapter.open["J1"].add(-1.)
            report = adapter.finish()
            self.assertEqual(report["J1"]["censored"], 1)
            replay = adapter.agents["J1"].replay
            self.assertEqual(len(replay), 1)
            self.assertIsNotNone(replay[0].successor)

    def test_queue_and_pending(self):
        self.assertEqual(cost(10, 5), -.15)
        self.assertEqual(cost(0, 0), 0)
        self.assertEqual(cost(5, 0), cost(0, 5))
        with self.assertRaises(ValueError):
            cost(0, -1)

    def test_frozen_target_and_reproducibility(self):
        a, b = Agent(23), Agent(23)
        state = (0.,)*DIM
        self.assertEqual(a.choose(state), b.choose(state))
        self.assertTrue(all(not p.requires_grad for p in a.target.parameters()))
        self.assertTrue(all(torch.equal(p, q) for p, q in zip(a.online.parameters(), b.online.parameters())))
        self.assertIsNone(a.optimizer)
        self.assertEqual(a.updates, 0)

    def test_wrong_checkpoint_rejected(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "bad.pth"
            torch.save({"network.0.weight": torch.zeros(128, 12)}, path)
            with self.assertRaises(ValueError):
                load_copy(path, digest(path))
