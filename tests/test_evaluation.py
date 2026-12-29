import tempfile
import unittest
from pathlib import Path
from research.audit_pilot import verify_prefix

from research.baseline import INPUT, NET
from research.demand import generate, plan, paths, SPLITS
from research.evaluate import score, observed_lanes
from research.gate import matched
from research.signals import validate_network, policy, Signal, LIGHTS


class Fairness(unittest.TestCase):
    def test_lane_coverage_includes_exits(self):
        groups = validate_network(INPUT / NET)
        lanes = observed_lanes(groups)
        self.assertEqual(len(lanes), 14)
        empty = dict.fromkeys(lanes, 0)
        for light in LIGHTS:
            for phase in (0, 2):
                policy("pressure", Signal(phase, 40), light, groups, empty, empty)

    def test_isolated_demand(self):
        seeds = list(plan())
        self.assertEqual(len(set(x[1] for x in seeds)), 12)
        self.assertEqual(len(set(x[2] for x in seeds)), 12)
        ranges = [set(range(lo, hi+1)) for lo, hi in SPLITS.values()]
        self.assertEqual(sum(map(len, ranges)), len(set.union(*ranges)))
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            self.assertEqual(generate(Path(a), "light", 100)[1], generate(Path(b), "light", 100)[1])
            with self.assertRaises(FileExistsError):
                generate(Path(a), "light", 100)
            with self.assertRaises(ValueError):
                generate(Path(a), "light", 3000)
        self.assertTrue(all(len(routes) == 5 for routes in paths().values()))

    def test_unmatched_and_missing_runs_rejected(self):
        r = dict(policy="native", status="ok", seed=1, inputs={"route":"abc"}, config={}, code={},
                 arguments=[], scheduled=2, sumo="1.22", python="3.12")
        s = dict(r, policy="pressure")
        names = ["native", "pressure"]
        matched([r,s], names)
        for k in r:
            with self.assertRaises(ValueError):
                matched([r,dict(s, **{k:"changed"})], names)
        for rows in ([r], [r,r]):
            with self.assertRaises(ValueError):
                matched(rows,names)

    def test_failures_have_no_delay_score(self):
        trips = [dict(id="v",arrival="10",departDelay="1",waitingTime="1",timeLoss="3")]
        for changes in (dict(teleports=1), dict(collision_samples=1), dict(scheduled=2), dict(arrived=0)):
            r = dict(teleports=0, collision_samples=0, scheduled=1, arrived=1)
            r.update(changes)
            with self.assertRaises(ValueError):
                score(trips, {"v":"E0"}, r)
            self.assertNotIn("mean_delay_s", r)

    def test_worst_origin(self):
        trips = [dict(id=str(i),arrival="10",departDelay=str(i),waitingTime="1",timeLoss="3")
                 for i in range(3)]
        r = dict(teleports=0,collision_samples=0,scheduled=3,arrived=3)
        score(trips, {"0":"A","1":"A","2":"B"}, r)
        self.assertEqual(r["worst_origin_mean_s"], 5)
        self.assertEqual(r["origin_delay"]["A"]["mean_s"], 3.5)

    def test_incomplete_trips_are_retained_as_failures(self):
        r = dict(teleports=0, collision_samples=0, scheduled=2, arrived=1)
        with self.assertRaises(ValueError):
            score([dict(id="v", arrival="10")], {"v": "A", "other": "B"}, r)
        self.assertEqual(r["unserved_ids"], ["other"])
        self.assertNotIn("mean_delay_s", r)

    def test_prefix_rejects_drift_and_missing_seconds(self):
        with tempfile.TemporaryDirectory() as a, tempfile.TemporaryDirectory() as b:
            short, long = Path(a), Path(b)
            for name, data in (("signals.csv", b"header\na\nb\n"), ("queues.csv", b"header\nq\n")):
                (short / name).write_bytes(data)
                (long / name).write_bytes(data + b"extra\n")
            verify_prefix(short, long, 1)
            with self.assertRaises(ValueError):
                verify_prefix(short, long, 2)
            (long / "queues.csv").write_bytes(b"header\nx\n")
            with self.assertRaises(ValueError):
                verify_prefix(short, long, 1)
