"""Prospective paired cutoff comparison. No fitting or changes to prior runs."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from contextlib import nullcontext
from pathlib import Path
import tempfile
import time
from research.phase33.pilot import full_episode,study,cal,ROOT,save,read,digest,require

TRACES = range(1900,1980)
ARMS = ("cutoff","full")


def regime(t):
    require(t in TRACES,"Outside Phase 34 training panel")
    return "surge" if t<1960 else "directional" if t<1972 else "light"


def run(dest,case,arm):
    require(arm in ARMS and case["regime"]==regime(case["trace"]) and cal.END==2100,"Assignment")
    # Phase 31 guards its own trace range. Restrict this worker to the new panel instead.
    previous = study.TRACES
    try:
        study.TRACES = TRACES
        with (full_episode() if arm=="full" else nullcontext()):
            obj = study.run(dest/arm,case)
    finally:
        study.TRACES = previous
    require(cal.END==2100,"Cutoff restoration")
    return dict(obj,window=arm)


def main():
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase34-"))
    print(dest,flush=True)
    require(cal.END==2100 and study.LIMIT==6000,"Limits")
    save(dest/"protocol.json",dict(base="be31e9e",code=digest(Path(__file__)),
        policy=digest(Path(study.__file__)),pressure=digest(Path(cal.__file__)),
        windows=[2100,6000],workers=5,traces=list(TRACES),split="train",seed_offset=10000,
        regimes=[regime(t) for t in TRACES],threshold=34,action="one age-30 switch extended to 60",
        controller="Phase 31 traffic, 15A seed 11 update 750, original prelude",
        primary="all paired timeouts, gridlock and outstanding time through 6000",
        harm="new timeout on cutoff recovery, trip delay on shared completions and late-action subset"))
    study.prior.check(dest)
    for arm in ARMS:
        (dest/arm).mkdir()
    cases = []
    for t in TRACES:
        route,h = study.generate(dest,regime(t),t,"train")
        for arm in ARMS:
            (dest/arm/route.name).write_bytes(route.read_bytes())
        cases.append(dict(trace=t,regime=regime(t),arm="traffic",threshold=34,seed=10000+t,
                          route=route.name,sha=h))
    require(len({c["sha"] for c in cases})==len(TRACES),"Duplicate demand")
    save(dest/"design.json",cases)
    results = []
    with ProcessPoolExecutor(5,initializer=study.prior.setup) as pool:
        jobs = [pool.submit(run,dest,c,a) for c in cases for a in ARMS]
        for f in as_completed(jobs):
            results.append(f.result())
            if len(results)%20==0:
                print(len(results),round(time.monotonic()-start,1),flush=True)
    save(dest/"results.json",sorted(results,key=lambda x:(x["trace"],x["window"])))
    save(dest/"complete.json",dict(seconds=time.monotonic()-start,
        hashes={f:digest(dest/f) for f in ("design.json","protocol.json","results.json")}))


if __name__=="__main__":
    main()
