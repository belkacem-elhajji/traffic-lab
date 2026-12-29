"""Instrument J1 without changing any recorded signal decision."""
from concurrent.futures import ProcessPoolExecutor,as_completed
from time import monotonic
from research.phase25.replay import (ROOT,SOURCE,Replay,Path,digest,require,read,save,
                                     trips,evaluate,export,tempfile)
from research.evaluate import observed_lanes


def update(previous,current):
    return {key:previous.get(key,0)+1 for key in current}


class Monitor(Replay):
    policy_name = "monitor"

    def start(self,c,out,groups):
        import traci.constants as tc
        super().start(c,out,groups)
        self.ids = tc.LAST_STEP_VEHICLE_ID_LIST
        self.inside = [k for k in c.lane.getIDList() if k.startswith(":J1_")]
        self.exit = sorted({d for p in (0,2) for ds in groups["J1",p].values() for d in ds})
        require(len(self.inside)==16 and len(self.exit)==4,"Network")
        for k in self.inside+self.exit:
            c.lane.subscribe(k,[tc.LAST_STEP_VEHICLE_HALTING_NUMBER,tc.LAST_STEP_VEHICLE_NUMBER,self.ids])
        self.rows,self.dwell,self.last,self.gap = [],{},set(),0

    def after_step(self,t,queues,r):
        self.t = t+1
        data = self.c.lane.getAllSubscriptionResults()
        self.dwell = update(self.dwell,((k,i) for k in self.inside for i in data[k][self.ids]))
        now = {i for k in self.exit for i in data[k][self.ids]}
        flow = len(now-self.last)
        self.gap = 0 if flow else self.gap+1
        self.last = now
        ages = sorted(self.dwell.values(),reverse=True)+[0]*3
        self.rows.append(dict(t=self.t,flow=flow,gap=self.gap,inside=len(self.dwell),
            first=ages[0],second=ages[1],third=ages[2],
            occupants=" ".join(sorted(k+"="+i for k,i in self.dwell))))

    def finish(self):
        export(self.out/"monitor.csv",self.rows)
        return super().finish()


def run(dest,item,act):
    obj = item["history"][act]
    path = SOURCE/obj["folder"]
    m = read(path/"manifest.json")
    require(all(digest(path/k)==h for k,h in (obj["hashes"]|m["inputs"]).items()),"Evidence")
    trace = item["trace"]
    require(1400<=trace<1430 and item["regime"]=="surge" and m["seed"]==10000+trace,"Panel")
    r = evaluate(dest,path/f"surge-{trace}.rou.xml",m["seed"],"monitor",6000,Monitor(path))
    out = dest/r["folder"]
    for k in ("inputs","config","seed","sumo","arguments","end_s","arrived","unfinished","teleports","collision_samples"):
        require(r.get(k)==m[k],k+str(r.get("error","")))
    for name in ("signals.csv","queues.csv"):
        require(digest(path/name)==digest(out/name),name)
    require(trips(path)==trips(out),"Trips")
    return dict(trace=trace,policy=item["policy"],action=act,source=path.name,folder=out.name,
        unfinished=r["unfinished"],seconds=r["end_s"],sha=digest(out/"monitor.csv"))


def main():
    start = monotonic()
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase26-"))
    print(dest,flush=True)
    require(digest(SOURCE/"results.json")==read(SOURCE/"complete.json")["results"],"Results")
    items = [x for x in read(SOURCE/"results.json") if x["regime"]=="surge" and x["spec"]["light"]=="J1"]
    require(len(items)==20 and len({x["trace"] for x in items})==10,"Grid")
    rows = []
    with ProcessPoolExecutor(4) as pool:
        jobs = [pool.submit(run,dest,x,a) for x in items for a in (0,1)]
        for job in as_completed(jobs):
            rows.append(job.result())
    save(dest/"verified.json",dict(code=digest(Path(__file__)),wall=monotonic()-start,
        rows=sorted(rows,key=lambda x:x["source"])))


if __name__=="__main__":
    main()
