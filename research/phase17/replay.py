"""Resample only training starts. Never alter the underlying trajectory."""
from collections import defaultdict, Counter
import random

from research.phase16.core import features, gap, bins


def cell(s):
    n = sum(features(s)[::3])
    return None if n < 10 else (s[12:], n // 10, bins(gap(s)))


def balanced(items, original, seed):
    rng = random.Random(seed)
    keys = [cell(x.state) for x in items]
    groups = defaultdict(lambda: ([], []))
    for i, key in enumerate(keys):
        if key is not None:
            groups[key][items[i].action].append(i)
    slots = [k for k, pair in groups.items() for _ in range(min(map(len, pair)))]
    quiet = [i for i,k in enumerate(keys) if k is None]
    result = []
    for step, batch in enumerate(original):
        keep = [i for i in batch if keys[i] is None]
        count = len(batch) - len(keep)
        if count % 2:
            if step % 2 and keep:
                keep.pop(rng.randrange(len(keep)))
                count += 1
            else:
                used = set(keep)
                keep.append(rng.choice([i for i in quiet if i not in used]))
                count -= 1
        if count // 2 > len(slots):
            raise ValueError("Insufficient supported pairs")
        for key, n in Counter(rng.sample(slots, count // 2)).items():
            for pool in groups[key]:
                keep.extend(rng.sample(pool, n))
        rng.shuffle(keep)
        if len(set(keep)) != len(batch):
            raise ValueError("Duplicate or missing transition")
        result.append(keep)
    return result

