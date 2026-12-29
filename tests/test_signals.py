import unittest

from research.baseline import INPUT, NET
from research.signals import Signal, Request, STATES, LIGHTS, validate_network, policy


class Signals(unittest.TestCase):
    def tick(self, clock, request):
        d = clock.decide(request)
        clock.observe(d, d.next_phase, STATES[d.next_phase])
        return d

    def test_repeated_requests_cannot_skip_yellow(self):
        clock = Signal()
        decisions = [self.tick(clock, Request.SWITCH) for _ in range(132)]
        self.assertEqual([x.next_phase for x in decisions], ([0]*30+[1]*3+[2]*30+[3]*3)*2)
        self.assertEqual(decisions[29].applied, "hold")
        self.assertEqual(decisions[31].legal, ())
        self.assertEqual(decisions[33].applied, "next_green")

    def test_hold_extends_native_green_but_cannot_starve(self):
        c = Signal()
        for _ in range(60):
            self.assertEqual(self.tick(c, Request.HOLD).next_phase, 0)
        self.assertEqual(c.legal(), ("switch",))
        self.assertEqual(self.tick(c, Request.HOLD).applied, "forced_switch")

    def test_simultaneous_and_independent(self):
        a,b = Signal(2,30), Signal(0,30)
        self.assertEqual([self.tick(x, Request.SWITCH).next_phase for x in [a,b]], [3,1])
        self.tick(a, Request.SWITCH)
        self.assertEqual(b.age, 1)

    def test_unexpected_and_stale(self):
        c = Signal()
        d = c.decide(Request.HOLD)
        with self.assertRaises(RuntimeError):
            c.observe(d, 1, STATES[1])
        with self.assertRaises(RuntimeError):
            c.observe(d, 0, STATES[2])
        self.tick(c, Request.HOLD)
        with self.assertRaises(ValueError):
            c.observe(d, 0, STATES[0])
        with self.assertRaises(ValueError):
            c.decide(None)

    def test_fixed_replay(self):
        for j in LIGHTS:
            c = Signal()
            phases = [self.tick(c, policy("scripted", c, j, {}, {}, {})).next_phase for _ in range(180)]
            self.assertEqual(phases, ([0]*42+[1]*3+[2]*42+[3]*3)*2)

    def test_pressure_uses_downstream_and_actuated_observes_gap(self):
        groups = validate_network(INPUT / NET)
        from collections import Counter
        q = Counter({"E0_0": 2})
        c = Signal(0, 35)
        self.assertEqual(policy("pressure",c,"J1",groups,q,q), Request.SWITCH)
        self.assertEqual(policy("actuated",c,"J1",groups,q,q), Request.SWITCH)
        self.assertEqual(policy("actuated",c,"J1",groups,q,Counter({"-E2_0": 1})), Request.HOLD)
        # E1 is downstream of both phases. Block E2/E3, downstream of phase 2 only.
        q.update({"E2_0": 5, "E3_0": 5})
        self.assertEqual(policy("pressure",c,"J1",groups,q,q), Request.HOLD)
