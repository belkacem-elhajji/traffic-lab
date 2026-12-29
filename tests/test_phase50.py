import unittest
from pathlib import Path
from research.phase50 import final as f
from research.phase50.report import common
from research.phase50.demo import NAMES


class Panel(unittest.TestCase):
    def test_locked(self):
        for seed in (1100,2601,2999,3024,3999):
            with self.assertRaises(ValueError):
                f.generate(Path("."),seed)
        self.assertEqual(len(f.JOBS)*len(f.TRACES),480)
        self.assertEqual(len(set(f.JOBS)),20)
        self.assertEqual({k for k,s in f.JOBS},set(f.ARMS+f.BASE))
        self.assertEqual(len(NAMES),8)

    def test_exclusion(self):
        rows = [dict(trace=3001,failed=int(k=="hybrid"),arm=k) for k,s in f.JOBS]
        self.assertEqual(common(rows),[])
        self.assertEqual(common([r for r in rows if r["arm"] in ("B","pressure")]),[3001])
