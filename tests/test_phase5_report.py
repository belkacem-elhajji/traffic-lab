import unittest

from research.reporting.phase5 import interval, summarize, METRICS


class PairedReporting(unittest.TestCase):
    def test_constant_effect(self):
        self.assertEqual(interval([[2., 2.], [2., 2.]], draws=100), [2., 2., 2.])

    def test_cutoff_cannot_improve_ranking(self):
        rows = []
        for regime in ("light", "directional", "surge"):
            for name in ("native", "actuated", "pressure", "ddqn-11", "ddqn-23"):
                for demand in range(4):
                    row = dict.fromkeys(METRICS, 10.)
                    row.update(split="validation", regime=regime, policy=name, demand=demand, status="ok")
                    if regime == "surge" and name == "ddqn-23" and demand == 2:
                        row.update(status="failed", mean_delay_s=None, unfinished=3)
                    rows.append(row)
        summary, effects = summarize(rows)
        incomplete = next(r for r in summary if r["regime"] == "surge" and r["policy"] == "ddqn")
        self.assertIsNone(incomplete["mean_delay_s"])
        self.assertEqual(incomplete["failures"], 1)
        self.assertEqual({r["metric"] for r in effects if r["regime"] == "surge"}, {"completion_pct"})
