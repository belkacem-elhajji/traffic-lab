"""Secondary timeout localization only. Excluded from prospective J1 scoring."""
import sys
import tempfile
from pathlib import Path
from research.phase26.collect import Monitor
from research.phase25.replay import Replay,evaluate,ROOT,read,save,digest,require,trips,export
from research.phase27.audit import load,classify
from research.phase27.collect import warning


class Mirror(Monitor):
    def start(self,c,out,groups):
        import traci.constants as tc
        Replay.start(self,c,out,groups)
        self.ids = tc.LAST_STEP_VEHICLE_ID_LIST
        self.inside = [k for k in c.lane.getIDList() if k.startswith(":J2_")]
        self.exit = sorted({d for p in (0,2) for ds in groups["J2",p].values() for d in ds})
        require(len(self.inside)==16 and len(self.exit)==4,"Network")
        for k in self.inside+self.exit:
            c.lane.subscribe(k,[tc.LAST_STEP_VEHICLE_HALTING_NUMBER,tc.LAST_STEP_VEHICLE_NUMBER,self.ids])
        self.rows,self.dwell,self.last,self.gap = [],{},set(),0


def main(src):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="mirror27-"))
    print(dest,flush=True)
    records = []
    for obj in read(src/"results.json"):
        path = src/obj["folder"]
        base = read(path/"manifest.json")
        if not base["unfinished"]:
            continue
        sensor = Mirror(path)
        r = evaluate(dest,path/obj["route"],obj["seed"],sensor.policy_name,6000,sensor)
        out = dest/r["folder"]
        require(all(r[k]==base[k] for k in ("inputs","config","seed","sumo","arguments","unfinished",
                "teleports","collision_samples")) and trips(path)==trips(out),"Replay")
        for f in ("signals.csv","queues.csv"):
            require(digest(out/f)==obj["hashes"][f],"Trajectory")
        sig = [v for v in load(path/"signals.csv") if v["light"]=="J2"]
        queues = load(path/"queues.csv")
        last = max(float(x["arrival"]) for x in trips(out))
        kind,start = classify(sensor.rows,r["unfinished"],last)
        checks = []
        for t,s in enumerate(sig):
            if s["legal"]!="hold|switch":
                continue
            q,m = queues[t-1],sensor.rows[t-1]
            args = [int(s["previous"]),int(s["age_before"]),
                sum(int(q[k]) for k in ("E1_0","-E4_0","-E5_0","-E6_0")),
                int(q["-E1_0"]),m["gap"],m["first"],m["second"]]
            checks.append(dict(t=t,phase=args[0],age=args[1],q=args[2],down=args[3],
                gap=args[4],one=args[5],two=args[6],alarm=warning(*args)))
        export(dest/f'{obj["trace"]}-J2.csv',checks)
        records.append(dict(trace=obj["trace"],classification=kind,onset=start,last=last,
            actual_J1=base["adapter"]["alerts"],mirror=[x["t"] for x in checks if x["alarm"]],
            final=sensor.rows[-1],folder=out.name))
    save(dest/"location.json",records)


if __name__=="__main__":
    main(Path(sys.argv[1]))
