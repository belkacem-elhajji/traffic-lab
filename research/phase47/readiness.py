"""Check frozen state/reward logs and the future matched panel without fitting any agent."""
from bisect import bisect_left
from pathlib import Path
import tempfile
import sys
import torch
from research.phase47 import pilot as p
from research.phase47.pilot import ROOT,OLD,read,save,digest,require,a
from research.phase25.replay import trips
from research.signals import validate_network
from research.baseline import NET


def audit(path,row,agent):
    require(all(digest(path/f)==h for f,h in row["hashes"].items()),"Raw files")
    m = read(path/"manifest.json")
    groups = validate_network(path/NET)
    events = read(path/"decisions.json")
    data = trips(path)
    due = a.schedule(path/row["route"])
    schedule = sorted(d for d,l in due.values())
    done = sorted(float(x["arrival"]) for x in data if float(x["arrival"])>=0)
    entered = {x["id"]:float(x["depart"]) for x in data if float(x["depart"])>=0}
    q = p.load(path/"queues.csv")
    require(m["seed"]==row["trace"]+10000 and digest(path/row["route"])==row["sha"]
            and row["before"]==row["after"]==p.weights(agent) and row["updates"]==row["explored"]==0,"Frozen")
    with torch.no_grad():
        values = agent.online(torch.tensor([e["state"] for e in events]))
        torch.testing.assert_close(values,torch.tensor([e["values"] for e in events]),atol=1e-6,rtol=1e-5)
    eta = 0
    for j in ("J1","J2"):
        seq = [e for e in events if e["light"]==j]
        lanes = [l for h in (0,2) for l in groups[j,h]]
        sums = {l:[0] for l in lanes}
        for sample in q:
            for l in lanes:
                sums[l].append(sums[l][-1]+int(sample[l]))
        def avg(l,t):
            return (sums[l][t]-sums[l][max(0,t-120)])/min(120,t)
        for i,e in enumerate(seq):
            t,h = e["t"],e["phase"]
            end = seq[i+1]["t"] if i+1<len(seq) else m["end_s"]
            require(e["index"]==e["values"].index(max(e["values"])),"Greedy")
            for z,l in enumerate(l for phase in (h,2-h) for l in sorted(groups[j,phase])):
                x = e["state"][z*a.WIDTH:(z+1)*a.WIDTH]
                ids = [v for v,(d,k) in due.items() if k+"_0"==l and d<t]
                counts = [sum(due[v][0]>=t-w for v in ids) for w in (15,120)]
                counts.append(sum(entered.get(v,t)>=t for v in ids))
                require(x[8:12]==[counts[0]/10,counts[1]/50,counts[2]/400,avg(l,t)/40],"History")
                require(sum(x[4:8])*10<=x[1]*40+1e-6,"ETA count")
                eta += round(sum(x[4:8])*10)
            raw = 0.
            for u in range(t,end):
                outstanding = bisect_left(schedule,u+1)-bisect_left(done,u+1)
                stopped = sum(int(q[u][l]) for l in lanes)
                worst = max(min(int(q[u][l]),avg(l,u+1)) for l in lanes)
                raw -= a.GAMMA**(u-t)*(outstanding+2*stopped+2*worst)/10000
            expected = raw*sum(a.GAMMA**k for k in range(33))/sum(a.GAMMA**k for k in range(end-t))
            if end==p.LIMIT:
                expected -= a.GAMMA**(end-t)*120*m["unfinished"]/10000
            require(abs(expected-e["return"])<1e-7,"Reward")
    return dict(trace=row["trace"],decisions=len(events),eta_samples=eta,seconds=row["seconds"],
        actions=[sum(e["index"]==i for e in events) for i in range(4)],
        **{k:m[k] for k in ("scheduled","unfinished","teleports","collision_samples","sumo","python")})


def main(src):
    p.configure()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="ready47-"))
    print(dest,flush=True)
    require(all(digest(src/f)==h for f,h in read(src/"complete.json")["hashes"].items()),"Evidence")
    plan = read(src/"plan.json")
    require(plan["mode"]=="check" and all(digest(ROOT/f)==h for f,h in plan["code"].items()),"Source")
    result = read(src/"new11-done.json")
    agent = p.restore(src/"seed11-0.pt",result["snapshots"]["0"],src/"plan.json",11,0)
    checks = [audit(src/r["folder"],r,agent) for r in result["rows"]]
    require(len(checks)==3 and all(c["eta_samples"] for c in checks),"Smoke coverage")
    hashes = read(OLD/"complete.json")["hashes"]
    require(digest(OLD/"complete.json")==read(ROOT/"results/phase41/audit.json")["source"] and
            digest(OLD/"plan.json")==hashes["plan.json"],"Prior plan")
    cases = []
    for split,start,n in (("train",1100,30),("validation",2600,12)):
        for i in range(n):
            regime = p.REGIMES[i%3]
            route,sha = p.generate(dest,regime,start+i,split)
            cases.append(dict(split=split,episode=i+1,trace=start+i,regime=regime,route=route.name,sha=sha))
    require(cases==read(OLD/"plan.json")["cases"],"Matched cases")
    for seed in p.SEEDS:
        file = OLD/"B"/f"{seed}-done.json"
        require(digest(file)==hashes["B/"+file.name],"Reference")
        p.reference(OLD/"B",seed,30,read(file)["snapshots"])
    save(dest/"readiness.json",dict(source=digest(src/"complete.json"),code=digest(Path(__file__)),
        checks=checks,matched=len(cases),references=p.SEEDS,parameters=sum(w.numel() for w in agent.online.parameters())))


if __name__=="__main__":
    main(Path(sys.argv[1]))
