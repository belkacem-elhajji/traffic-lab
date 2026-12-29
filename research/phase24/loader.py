"""Portable read-only Phase 24 loader. Only the Python standard library is needed."""
from pathlib import Path
import gzip
import hashlib
import json
import math


def require(condition,message):
    if not condition:
        raise ValueError(message)


def fold(trace):
    require(1400<=trace<1430,"Outside training panel")
    return ((trace-1400)//3)%5


def pairs(root,*,leave_out=None,held=False):
    """Yield intact pairs. Set leave_out=0..4, held=True to get the omitted traces."""
    require(leave_out in (None,0,1,2,3,4) and (not held or leave_out is not None),"Fold")
    root = Path(root)
    m = json.loads((root/"manifest.json").read_text())
    raw = (root/"pairs.jsonl").read_bytes()
    require(hashlib.sha256(raw).hexdigest()==m["hashes"]["pairs.jsonl"],"Replay digest")
    rows = [json.loads(line) for line in raw.splitlines()]
    require(len(rows)==len({r["key"] for r in rows})==m["accepted"],"Missing or duplicate pair")
    for r in rows:
        require(r["policy"]==m["policy"],"Mixed controllers")
        require([b["action"] for b in r["branches"]]==[0,1] and
                all(b["unfinished"]==0 for b in r["branches"]),"Unpaired or censored")
        if leave_out is None or (fold(r["trace"])==leave_out)==held:
            yield r


def batches(root,*,variant="discounted",light=None,leave_out=None,held=False):
    """Yield pairs of transitions. Never independently split or shuffle branches."""
    require(light in (None,"J1","J2"),"Unknown light")
    for r in pairs(root,leave_out=leave_out,held=held):
        if light is not None and r["light"]!=light:
            continue
        yield tuple(dict(pair=r["key"],light=r["light"],state=tuple(r["state"]),
                         action=b["action"],**b["windows"][variant]) for b in r["branches"])


def verify(root):
    """Rebuild the stored window sums, legal successors and masks from the export."""
    root = Path(root)
    meta = json.loads((root/"manifest.json").read_text())
    for name,h in meta["hashes"].items():
        file = (root/name).resolve()
        require(file.is_relative_to(root.resolve()) and hashlib.sha256(file.read_bytes()).hexdigest()==h,name)
    checks = 0
    for pair in pairs(root):
        for b in pair["branches"]:
            name = "sequences/"+b["sequence"]
            require(name in meta["hashes"],"Sequence manifest")
            with gzip.open(root/name,"rt") as fp:
                seq = json.load(fp)
            require(seq["key"]==pair["key"] and seq["initial"]==pair["state"]
                    and seq["action"]==b["action"] and seq["terminal"],"Sequence label")
            t = seq["start"]
            choices = seq["choices"][pair["light"]]
            for k,(cost,gamma,n) in meta["config"].items():
                w = b["windows"][k]
                stop = next((x for x in choices if x[0]>=t+n),None)
                length = (stop[0] if stop else seq["end"])-t
                require(w["seconds"]==length and w["terminal"]==(stop is None)
                        and w["next_state"]==(stop[1] if stop else None),"Endpoint")
                require(w["bootstrap"]==(gamma**length if stop else 0.),"Bootstrap")
                counts = seq["counts"][cost]
                require(len(counts)==seq["end"]-t and min(counts)>=0,"Timeline")
                expected = -math.fsum(v*gamma**i for i,v in enumerate(counts[:length]))/100
                require(abs(expected-w["reward"])<1e-6,"Reward")
                checks += 1
    return checks


if __name__=="__main__":
    import sys
    print("Verified windows",verify(Path(sys.argv[1]) if len(sys.argv)>1 else Path(__file__).parent))
