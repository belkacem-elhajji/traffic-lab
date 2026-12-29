import unittest
from research.phase35.audit import origins


class AccountingTests(unittest.TestCase):
    def test_components_and_signs(self):
        def trip(entry,loss):
            return dict(departDelay=entry,timeLoss=loss,arrival=50)
        a = dict(v=trip(5,9),w=trip(4,4))
        b = dict(v=trip(12,6),w=trip(2,4))
        total,x,y = origins([a,b],dict(v="X",w="Y"))
        self.assertEqual((total["entry"],total["on_road"],total["delay"]),(2.5,-1.5,1))
        self.assertEqual((x["increased"],y["decreased"]),(1,1))

    def test_incomplete(self):
        a = dict(v=dict(arrival=-1))
        with self.assertRaises(ValueError):
            list(origins([a,a],dict(v="X")))
