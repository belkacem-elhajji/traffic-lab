"""Check raw files, frozen choices, paired demand and scheduled-vehicle outcomes."""
import sys
import time
import tempfile
from pathlib import Path
import torch
from research.phase50 import final as f
from research.phase50.final import ROOT,read,save,digest,require,p
from research.phase48.audit import score,trips,export
from research.phase45.offline import schedule


def main(src):
    p.configure()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="audit50-"))
    print(dest,flush=True)
    plan = read(src/"plan.json")
    require(plan["protocol"]==digest(ROOT/"docs/FINAL_PROTOCOL.md") and
        plan["code"]==digest(Path(f.__file__)) and read(src/"gate.json")["status"]=="passed" and
        plan["jobs"]==list(map(list,f.JOBS)) and [c["trace"] for c in plan["cases"]]==list(f.TRACES),"Plan")
    refs,logs,roads,files = {},[],[],{}
    start = time.monotonic()
    def wait(path):
        while not path.exists() or time.time()-path.stat().st_mtime<1:
            require(time.monotonic()-start<1800,"Missing result")
            time.sleep(2)
    for k,s in f.JOBS:
        name = k+str(s) if s else k
        file = src/(name+"-done.json")
        wait(file)
        files[file.name] = digest(file)
        agent = f.model(k,s)
        for c,r in zip(plan["cases"],read(file),strict=True):
            path = src/r["folder"]
            m = read(path/"manifest.json")
            t = c["trace"]
            require((r["arm"],r["seed"])==(k,s) and all(c[l]==r[l] for l in c)
                and m["policy"]==name and m["seed"]==t+10000 and m["inputs"][c["route"]]==c["sha"]
                and all(digest(path/l)==h for l,h in (r["hashes"]|m["inputs"]).items()),"Inputs")
            cfg = [m[l] for l in ("inputs","config","seed","scheduled","sumo","arguments","code")]
            require(refs.setdefault(t,cfg)==cfg and (m["status"]=="ok" or p.timeout_only(m)) and
                    not m["collision_samples"] and not m["teleports"],"Matching or safety")
            sig = p.load(path/"signals.csv")
            require(len(sig)==2*m["end_s"] and all(30<=int(x["age_before"])<=60 for x in sig
                if x["applied"] in ("switch","forced_switch")),"Green")
            if agent:
                v = m["adapter"]
                require(v["epsilon"]==v["random"]==0 and v["weights"]==plan["weights"][k+str(s)]
                        ==p.weights(agent),"Weights")
                events = read(path/"decisions.json")
                p.verify(sig,events,m["end_s"])
                with torch.no_grad():
                    values = agent.online(torch.tensor([e["state"] for e in events]))
                require(values.argmax(1).tolist()==[e["index"] for e in events],"Greedy predictions")
            common = dict(arm=k,seed=s,trace=t,regime=c["regime"],split="test")
            rows = score(m,trips(path),schedule(path/c["route"]))
            roads.extend(dict(**common,**o) for o in rows[1:])
            logs.append(dict(**common,**rows[0],folder=r["folder"],seconds=m["wall_s"],queue=m["p95_network_queue"],
                stopped=m.get("mean_stopped_s"),end=m["end_s"],collisions=m["collision_samples"],teleports=m["teleports"]))
        print(name,len(logs),flush=True)
    wait(src/"complete.json")
    done = read(src/"complete.json")
    require(files.items()<=done["hashes"].items() and all(digest(src/l)==h for l,h in done["hashes"].items()),"Integrity")
    export(dest/"runs.csv",logs)
    export(dest/"origins.csv",roads)
    save(dest/"audit.json",dict(code=digest(Path(__file__)),source=digest(src/"complete.json"),
        seconds=done["seconds"],runs=len(logs),failures=sum(r["failed"] for r in logs),
        collisions=0,teleports=0,hashes={l:digest(dest/l) for l in ("runs.csv","origins.csv")}))


if __name__=="__main__":
    main(Path(sys.argv[1]))
