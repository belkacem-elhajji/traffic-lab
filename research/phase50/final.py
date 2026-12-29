"""One locked final panel. No fitting or checkpoint selection."""
from pathlib import Path
from concurrent.futures import ProcessPoolExecutor,as_completed
import argparse
import time
import tempfile
import random
import xml.etree.ElementTree as ET
import torch
from research.phase49 import pilot as p
from research.phase47 import pilot as deep
from research.phase49.pilot import ROOT,OLD,read,save,digest,require,weights,SEEDS,BASE,REGIMES,a,LIMIT
from research.demand import paths,rate,HORIZON,SPLITS

ARMS = ("B","new","hybrid")
TRACES = tuple(range(3000,3024))
JOBS = [(k,s) for k in ARMS for s in SEEDS]+[(k,0) for k in BASE]
ARCHIVE = {"B":(41,OLD),"new":(48,ROOT/"runs/phase48-82jsx38n"),"hybrid":(49,ROOT/"runs/phase49-iy91jt_l")}


def model(k,s):
    if k=="graded":
        return a.graded()
    if k not in ARMS:
        return None
    phase,src = ARCHIVE[k]
    require(digest(src/"complete.json")==read(ROOT/f"results/phase{phase}/audit.json")["source"],"Archive")
    f = f"B/{s}-done.json" if k=="B" else f"{k}{s}-done.json"
    require(digest(src/f)==read(src/"complete.json")["hashes"][f],"Results")
    hashes = read(src/f)["snapshots"]
    if k=="B":
        return p.reference(src/"B",s,30,hashes)
    return (p if k=="hybrid" else deep).restore(src/f"seed{s}-30.pt",hashes["30"],src/"plan.json",s,30)


def generate(dest,seed):
    require(seed in TRACES and SPLITS["test"][0]<=seed<=SPLITS["test"][1],"Locked panel")
    regime = REGIMES[(seed-3000)%3]
    rng = random.Random(seed)
    options = paths()
    root = ET.Element("routes")
    from research.demand import ORIGINS
    for t in range(HORIZON):
        for i,origin in enumerate(ORIGINS):
            if rng.random()<rate(regime,origin,t):
                v = ET.SubElement(root,"vehicle",id=f"v{t}_{i}",depart=str(t))
                ET.SubElement(v,"route",edges=" ".join(rng.choice(options[origin])))
    ET.indent(root)
    route = dest/f"{regime}-{seed}.rou.xml"
    with route.open("xb") as fp:
        ET.ElementTree(root).write(fp,encoding="utf-8",xml_declaration=True)
    return dict(trace=seed,regime=regime,route=route.name,sha=digest(route))


def worker(dest,k,s):
    p.configure()
    agent = model(k,s)
    name = k+str(s) if s else k
    rows = []
    for c in read(dest/"plan.json")["cases"]:
        route = dest/c["route"]
        require(digest(route)==c["sha"],"Demand")
        adapter = a.old.Fixed() if k=="fixed30" else None
        if agent:
            cls = {"new":deep.a.Policy,"B":a.old.Policy}.get(k,a.Policy)
            adapter = cls(name,agent,route,0)
        m = p.evaluate(dest,route,c["trace"]+10000,name,LIMIT,adapter)
        require(m["status"]=="ok" or p.timeout_only(m),str(m.get("error")))
        path = dest/m["folder"]
        files = ["manifest.json","signals.csv","queues.csv","trips.xml"]
        if agent:
            files.append("decisions.json")
            v = m["adapter"]
            require(v["weights"]==weights(agent) and v["epsilon"]==v["random"]==0,"Frozen")
        row = dict(**c,arm=k,seed=s,folder=path.name,hashes={f:digest(path/f) for f in files})
        save(dest/f"{name}-{c['trace']}.json",row)
        rows.append(row)
    save(dest/f"{name}-done.json",rows)
    return name


def main(final):
    p.configure()
    start = time.monotonic()
    frozen = {}
    for k,s in JOBS:
        agent = model(k,s)
        if agent:
            frozen[k+str(s)] = weights(agent)
    require(len(frozen)==16 and len(set(frozen.values()))==16,"Models")
    print("Frozen models verified",flush=True)
    if not final:
        return
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase50-"))
    print(dest,flush=True)
    p.check(dest)
    cases = [generate(dest,t) for t in TRACES]
    require(len({c["sha"] for c in cases})==24,"Trace reuse")
    save(dest/"plan.json",dict(cases=cases,jobs=JOBS,weights=frozen,torch=str(torch.__version__),
         protocol=digest(ROOT/"docs/FINAL_PROTOCOL.md"),code=digest(Path(__file__))))
    with ProcessPoolExecutor(5) as pool:
        jobs = [pool.submit(worker,dest,k,s) for k,s in JOBS]
        names = [f.result() for f in as_completed(jobs)]
    save(dest/"complete.json",dict(seconds=time.monotonic()-start,
        hashes={f:digest(dest/f) for f in ["plan.json","gate.json"]+[n+"-done.json" for n in names]}))


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--final",action="store_true")
    main(parser.parse_args().final)
