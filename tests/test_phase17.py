import unittest
from research.ddqn import Transition
from research.phase17.replay import balanced, cell


def item(n,a,age=0):
    return Transition((n/40,n/40,0)+(0,)*9+(1,0,age),a,-1,1,None)


class ReplayTest(unittest.TestCase):
    def test_strata(self):
        self.assertIsNone(cell(item(9,1).state))
        for x in (item(20,0),item(10,0,.1)):
            self.assertNotEqual(cell(item(10,0).state),cell(x.state))

    def test_pairing(self):
        data=[item(10,0)]*4+[item(11,1)]*2+[item(4,0)]*4
        orig=[[0,1,2,6]]*10
        draws=balanced(data,orig,42)
        self.assertEqual(draws,balanced(data,orig,42))
        for batch in draws:
            self.assertEqual(len(set(batch)),4)
            self.assertEqual(sum(i<4 for i in batch),sum(4<=i<6 for i in batch))
            self.assertIn(sum(i<6 for i in batch),(2,4))

    def test_refuse_unmatched(self):
        with self.assertRaises(ValueError):
            balanced([item(10,0),item(11,1,.1)],[[0,1]],1)

