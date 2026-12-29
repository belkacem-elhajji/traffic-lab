import json
from pathlib import Path
import unittest
import xml.etree.ElementTree as ET

from research.baseline import INPUT, NET, ADD, ROUTES, ROOT, summarize, digest


class Metrics(unittest.TestCase):
    def setUp(self):
        self.rows = [
            dict(id="a", arrival="15", timeLoss="2", departDelay="1", waitingTime="1"),
            dict(id="b", arrival="16", timeLoss="4", departDelay="3", waitingTime="2"),
        ]

    def test_insertion_delay_included(self):
        r = summarize(self.rows, {"a", "b"})
        self.assertEqual((r["mean_delay_s"], r["p95_delay_s"], r["mean_stopped_s"]), (5, 7, 1.5))

    def test_missing_duplicate_unfinished_rejected(self):
        for trips in [self.rows[:1], self.rows + self.rows[:1],
                      [self.rows[0], dict(self.rows[1], arrival="-1")]]:
            with self.assertRaises(ValueError):
                summarize(trips, {"a", "b"})

    def test_scenario_identity(self):
        fixture = json.loads((ROOT / "results/fixed-42.json").read_text())
        self.assertEqual(fixture["inputs"], {n: digest(INPUT / n) for n in [NET, ADD, ROUTES]})
        vehicles = ET.parse(INPUT / ROUTES).findall("vehicle")
        self.assertEqual(len(vehicles), 322)
        self.assertEqual(len({v.get("id") for v in vehicles}), 322)
        self.assertEqual(len(ET.parse(INPUT / ADD).findall("laneAreaDetector")), 8)

    def test_static_signal_plan(self):
        lights = ET.parse(INPUT / NET).findall("tlLogic")
        self.assertEqual([x.get("id") for x in lights], ["J1", "J2"])
        for light in lights:
            self.assertEqual(light.get("type"), "static")
            phases = light.findall("phase")
            self.assertEqual([int(x.get("duration")) for x in phases], [42, 3, 42, 3])
            self.assertEqual(["y" in x.get("state") for x in phases], [False, True, False, True])

    @unittest.skipUnless((ROOT / "legacy/manifest.json").exists(), "Local legacy archive unavailable")
    def test_legacy_sources_match_inventory(self):
        manifest = json.loads((ROOT / "legacy/manifest.json").read_text())
        copies = list((ROOT / "legacy").glob("*/*.py.txt"))
        self.assertGreaterEqual(len(copies), 7)
        for f in copies:
            self.assertTrue(any(r["group"] == f.parent.name and Path(k.replace(chr(92), "/")).name == f.stem
                                and r["sha256"] == digest(f) for k, r in manifest.items()))


if __name__ == "__main__":
    unittest.main()
