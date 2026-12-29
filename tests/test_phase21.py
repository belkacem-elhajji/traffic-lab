import unittest
import numpy as np
from research.phase21.core import bootstrap,choose,folds,metric,winner
from research.phase21.score import windows,evaluate,COSTS
from research.phase21.sensitivity import extended


class ReturnTests(unittest.TestCase):
    def test_decision_boundary(self):
        raw = [dict(seconds=33,successor=1) for _ in range(40)]
        ends = windows(raw,1340,False)
        self.assertEqual(ends["legal",120],132)
        self.assertEqual(ends["fixed",120],120)
        self.assertNotIn(("full",0),ends)
        raw[-1]["successor"] = None
        ends = extended(raw,1320)
        self.assertEqual(ends["legal",1800],1320)
        self.assertEqual(ends["fixed",1800],1320)
        self.assertEqual(ends["legal",1200],1221)
        with self.assertRaises(ValueError):
            windows(raw,1320,False)
        with self.assertRaises(ValueError):
            windows(raw[:2],75,False)

    def test_time_origin(self):
        per = {k:np.array([999.,-2.,-3.,-4.]) for k in COSTS}
        results = list(evaluate(per,1,{("fixed",2):2}))
        self.assertEqual(len(results),12)
        for x in results:
            self.assertAlmostEqual(x["value"],-2-3*x["gamma"])

    def test_preferences(self):
        p = choose(np.array([1.,-1.,0.]))
        right,loss = metric(np.array([-2.,-3.,4.]),p)
        np.testing.assert_equal(right,[1,0,.5])
        np.testing.assert_equal(loss,[0,3,2])

    def test_selection_by_trace(self):
        traces = np.repeat([1000+i for i in range(30) if i%3],2)
        for fold,train,test in folds(traces):
            self.assertFalse(set(traces[train])&set(traces[test]))
            self.assertEqual(test.sum(),4)
            risk = np.ones((len(traces),2))
            risk[train,0] = 0
            risk[test,0] = 100
            self.assertEqual(winner(risk,[0,1],train),0)

    def test_cluster_weights(self):
        rows = [dict(seed=s,regime=r,trace=t) for s in (11,23) for r,t in
                (("directional",1),("surge",2),("surge",3))]
        x = np.arange(6)
        b = bootstrap(rows,np.column_stack([x,x+5]),200)
        np.testing.assert_allclose(b[:,1]-b[:,0],5)

    def test_expanded_censoring(self):
        from research.phase21.extended import expand
        raw = [dict(seconds=33,successor=1) for _ in range(60)]
        d = expand(raw,2000,False)
        self.assertEqual(d["legal",1800],1815)
        self.assertNotIn(("full",0),d)
        with self.assertRaises(ValueError):
            expand(raw[:45],1500,False)
