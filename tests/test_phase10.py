import unittest
import torch
from research.ddqn import Agent, Transition, GAMMA
from research.phase8.pilot import windows
from research.phase10.correction import Trace, free


def state(n):
    return (0.,)*12 + (1.,0.,n/30)


class CorrectionTests(unittest.TestCase):
    def run_trace(self, actions, durations, terminal=False):
        a = Agent(1)
        with torch.no_grad():
            for net, values in ((a.online,[1.,2.]),(a.target,[100.,3.])):
                for p in net.parameters():
                    p.zero_()
                net[-1].bias.copy_(torch.tensor(values))
        raw = [Transition(state(i%30),act,2.,dt,state((i+1)%30) if
                          i+1<len(actions) or not terminal else None)
               for i,(act,dt) in enumerate(zip(actions,durations))]
        a.replay.extend(windows(raw))
        trace = Trace(a)
        trace.append(raw,list(a.replay))
        return trace.backup([a.replay[0]]).item(), trace.flush()[0]

    def test_mask(self):
        free(state(29))
        for s in (state(-1),state(30),(0.,)*15):
            with self.assertRaises(ValueError):
                free(s)

    def test_first_disagreement(self):
        y,h = self.run_trace([0,0,1,1],[33]*4)
        self.assertAlmostEqual(y,2+GAMMA**33*3,5)
        self.assertEqual(h,[False,132,33,True,True,False,1])

    def test_keep_first_and_bootstrap(self):
        y,h = self.run_trace([0,1,1,1,0],[33,1,33,33,33])
        self.assertAlmostEqual(y,2*sum(GAMMA**i for i in [0,33,34,67])+GAMMA**100*3,5)
        self.assertEqual(h[2],100)

    def test_uncut(self):
        y,h = self.run_trace([0,1,1,1],[33]*4)
        self.assertAlmostEqual(y,2*sum(GAMMA**i for i in [0,33,66,99])+GAMMA**132*3,5)
        self.assertFalse(h[3])

    def test_terminal(self):
        y,h = self.run_trace([0,1],[1,8],True)
        self.assertAlmostEqual(y,2+2*GAMMA,5)
        self.assertTrue(h[5])

    def test_long_trace_and_censor(self):
        y,h = self.run_trace([0]*25+[1],[1]*26,True)
        self.assertEqual(h[2],1)
        y,h = self.run_trace([1]*24+[0],[1]*25,True)
        self.assertEqual(h[2],24)
        self.assertAlmostEqual(y,2*sum(GAMMA**i for i in range(24))+GAMMA**24*3,5)
        self.assertFalse(list(windows([Transition(state(0),0,1.,1,state(1))])))


    def test_batch_matches_independent_scalar_walk(self):
        a = Agent(23)
        tr = Trace(a)
        expected = []
        for n in (33, 135):
            raw = [Transition(state(i%30), int(i%8 != 3), -i/50, 1,
                              state((i+1)%30) if i+1<n else None) for i in range(n)]
            items = list(windows(raw))
            a.replay.extend(items)
            tr.append(raw,items,n==33)
            with torch.no_grad():
                for i in range(n):
                    value = 0.
                    for k in range(i,n):
                        s = torch.tensor(raw[k].state)
                        greedy = int(a.online(s).argmax())
                        if k>i and (k-i==120 or raw[k].action!=greedy):
                            value += GAMMA**(k-i)*float(a.target(s)[greedy])
                            break
                        value += GAMMA**(k-i)*raw[k].reward
                    expected.append(value)
        torch.testing.assert_close(tr.backup(list(a.replay)),torch.tensor(expected))

    def test_longest_cut_and_no_terminal_bootstrap(self):
        y,h = self.run_trace([1]*119+[0],[1]*120,True)
        self.assertEqual(h[2],119)
        y,h = self.run_trace([1]*120,[1]*120,True)
        self.assertEqual(h[2],120)
        self.assertAlmostEqual(y,2*sum(GAMMA**i for i in range(120)),4)
