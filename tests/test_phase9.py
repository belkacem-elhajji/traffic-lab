from collections import Counter, defaultdict, deque
import random
import unittest

from research.ddqn import encode
from research.signals import Signal
from research.phase9.sensitivity import GROUPS, LINK, decode, variants, pressure
from research.phase9.exploration import flags, events, boundaries, replay_counts


class FrozenDiagnostics(unittest.TestCase):
    def setUp(self):
        self.j = "J1"
        self.q = defaultdict(int, {"-E2_0": 8, "E0_0": 2, "E1_0": 6})
        self.n = defaultdict(int, {"-E2_0": 12, "E0_0": 4})
        self.s = encode(self.j, Signal(0, 35), GROUPS, self.q, self.n)
        support = defaultdict(set)
        for k in ("-E2_0", "E0_0"):
            for count in (4,7,9,12):
                support[k,count] = set(range(count+1))
        self.pairs = {name:(a,b) for name,a,b in variants(self.j,self.s,support,(1,12))}

    def test_isolation(self):
        self.assertEqual(len(self.pairs), 5)
        for name, (a,b) in self.pairs.items():
            self.assertEqual(a[12:], b[12:])
            _,lanes,q,n = decode(self.j,a)
            _,_,q2,n2 = decode(self.j,b)
            if name == "downstream":
                self.assertEqual([i for i in range(12) if a[i]!=b[i]], [2,5,11])
                self.assertEqual(q2[LINK[self.j]], 12)
            if name in ("red_queue","green_queue"):
                self.assertEqual(n,n2)
                self.assertEqual(sum(q[k]!=q2[k] for k in lanes), 1)
            if name in ("direction","moving"):
                self.assertEqual(sum(n.values()),sum(n2.values()))
                self.assertEqual(sum(q.values()),sum(q2.values()))
            if name == "moving":
                self.assertEqual(q,q2)
            if name == "direction":
                self.assertEqual((pressure(self.j,a),pressure(self.j,b)),(0,1))

    def test_illegal_age_and_unphysical_count(self):
        with self.assertRaises(ValueError):
            decode(self.j, (*self.s[:-1],1.))
        with self.assertRaises(ValueError):
            decode(self.j, (1.,*self.s[1:]))

    def test_exclude_initial_and_bootstrap(self):
        times = events([dict(seconds=n) for n in (33,1,34,33,33,1)])
        self.assertEqual(times[0],30)
        self.assertEqual(boundaries(times,0,134),(1,5))
        self.assertEqual(boundaries(times,1,1),(2,2))
        with self.assertRaises(ValueError):
            boundaries(times,0,120)

    def test_rng_integrity(self):
        gen = random.Random("23/J1/18")
        raw, expected = [], []
        for _ in range(80):
            flag = gen.random() < .4
            expected.append(int(flag))
            raw.append(dict(action=gen.randrange(2) if flag else 0))
        self.assertEqual(flags(23,"J1",18,.4,raw), expected)
        raw[expected.index(1)]["action"] ^= 1
        with self.assertRaises(ValueError):
            flags(23,"J1",18,.4,raw)

    def test_minibatch_reconstruction(self):
        gen = random.Random(12)
        counts, state = replay_counts(gen.getstate(), [2310,5021], steps=5)
        reference = Counter()
        for size in (2310,5021):
            for _ in range(5):
                reference.update(gen.sample(deque(range(size)),128))
        self.assertEqual(counts,reference)
        self.assertEqual(gen.getstate(),state)
