"""Exercise every action in SUMO with random choices and no optimization."""
from pathlib import Path
import tempfile
from research.phase47 import pilot as p


def main():
    p.configure()
    dest = Path(tempfile.mkdtemp(dir=p.ROOT/"runs",prefix="actions47-"))
    print(dest,flush=True)
    route,sha = p.generate(dest,"directional",161,"pilot")
    agent = p.a.Agent(11)
    before = p.weights(agent)
    adapter = p.a.Policy("exercise",agent,route,1.)
    m = p.evaluate(dest,route,10161,"exercise",p.LIMIT,adapter)
    p.require(m["status"]=="ok" or p.timeout_only(m),"Simulation")
    folder = dest/m["folder"]
    events = p.read(folder/"decisions.json")
    p.verify(p.load(folder/"signals.csv"),events,m["end_s"])
    counts = [sum(e["index"]==i for e in events) for i in range(4)]
    p.require(all(counts) and before==p.weights(agent) and not agent.updates,"Coverage")
    p.require(sum(t[3]==0 for t in adapter.batch)==2 and len(adapter.batch)==len(events),"Terminal")
    p.require(all(len(t[0])==len(t[4])==len(p.a.FIELDS) for t in adapter.batch),"Replay")
    p.save(dest/"exercise.json",dict(code=p.digest(Path(__file__)),trace=161,route=sha,seed=11,
        epsilon=1,updates=agent.updates,counts=counts,seconds=m["wall_s"],unfinished=m["unfinished"],
        hashes={f:p.digest(folder/f) for f in ("manifest.json","signals.csv","decisions.json","trips.xml")}))


if __name__=="__main__":
    main()
