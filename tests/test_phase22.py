import unittest
import numpy as np
from research.phase22.core import boundaries,endpoints,discounts,returns,inside
from research.phase22.report import moments


class ReadinessTests(unittest.TestCase):
    def test_endpoints(self):
        times=np.array([30,31,1830,1831,1840])
        idx,n,term=endpoints(times,1800)
        np.testing.assert_array_equal(idx,[2,3,4,4])
        np.testing.assert_allclose(discounts(n,term,.9995),[.9995**1800]*2+[0,0])
        np.testing.assert_array_equal(discounts(n,term,1.),[1,1,0,0])
        _,_,term=endpoints(np.array([30,1830]),1800)
        self.assertTrue(term[0])

    def test_intermediate(self):
        t=np.array([2,4,7,9,12])
        np.testing.assert_array_equal(inside(t,[2,3],[9,12],[1,1,0,1,1]),[1,2])

    def test_discount(self):
        for gamma in (.995,.9995,1.):
            values=returns([-1.,-2.,-3.,-4.],np.array([0,2]),np.array([2,4]),gamma)
            np.testing.assert_allclose(values,[-1-2*gamma,-3-4*gamma])

    def test_terminal_and_reset(self):
        state=[0]*12+[1,0,0]
        x=dict(state=state,action=0,seconds=1,successor=None)
        np.testing.assert_array_equal(boundaries([x],31),[30,31])
        for bad in ([x,x],[dict(x,successor=state)],[dict(x,state=state[:-1]+[1])]):
            with self.assertRaises(ValueError):
                boundaries(bad,31)

    def test_scale(self):
        self.assertAlmostEqual(moments(np.array([1.,3.]),np.array([1,3])),np.sqrt(7))

    def test_overlap(self):
        from research.phase22.overlap import disjoint,first
        self.assertEqual(disjoint([(0,3),(1,4),(3,6),(0,6)]),2)
        np.testing.assert_array_equal(first(np.array([1,4,5,8]),[True,False,True,True]),[4,1,3,np.inf])
