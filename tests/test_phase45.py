import unittest
from research.phase45.pilot import gate,identical


class Demand(unittest.TestCase):
    def test_thresholds(self):
        e = dict(clear=True,main_sum=1400,recent=[18,4,5],waiting=[0,0,0])
        self.assertTrue(gate("demand",120,0,e))
        self.assertFalse(gate("pending",120,0,e))
        self.assertFalse(gate("guard",120,0,e))
        e.update(recent=[0,0,0],waiting=[10,0,0])
        self.assertTrue(gate("combined",120,0,e))
        self.assertFalse(gate("combined",120,1,e))
        e["waiting"][1]=1
        self.assertFalse(gate("combined",120,0,e))

    def test_path(self):
        e = dict(light="J1",phase=0,t=130,model_index=2,index=0,pressure_index=0,
                 clear=True,recent=[0,0,0],waiting=[11,0,0])
        self.assertTrue(identical("combined",[e]))
        self.assertFalse(identical("demand",[e]))
        self.assertFalse(identical("B",[e]))
        self.assertFalse(identical("combined",[e,dict(e,t=200)]))

    def test_request_and_entry_boundaries(self):
        from pathlib import Path
        from unittest.mock import patch
        from research.phase45.offline import reconstruct
        schedule = {"a":(0,"E0"),"b":(120,"-E2"),"c":(119,"-E3")}
        trips = [dict(id="a",depart="120"),dict(id="b",depart="121"),dict(id="c",depart="-1")]
        with patch("research.phase45.offline.schedule",return_value=schedule), patch(
                "research.phase45.offline.trips",return_value=trips):
            at = reconstruct(Path("."),"route")
        self.assertEqual(at(120),([1,0,1],[1,0,1]))
        self.assertEqual(at(121),([0,1,1],[0,1,1]))
        self.assertEqual(at(242),([0,0,0],[0,0,1]))
