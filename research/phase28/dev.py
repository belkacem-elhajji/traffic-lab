"""Dual-junction passive sensing on saved demand and signal trajectories."""
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
import tempfile
from research.phase25.replay import Replay,source,trips,ROOT,digest,require,read,save,evaluate
from research.phase26.collect import Monitor
from research.phase27.mirror import Mirror


class Dual:
    def start(self,c,out,groups):
        self.sensors = {}
        for j,cls in (("J1",Monitor),("J2",Mirror)):
            sensor = cls.__new__(cls)
            folder = out/j
            folder.mkdir()
            sensor.start(c,folder,groups)
            self.sensors[j] = sensor
        super().start(c,out,groups)

    def after_step(self,t,queues,r):
        for sensor in self.sensors.values():
            sensor.after_step(t,queues,r)
        if isinstance(self,Replay):
            self.t = t+1
        else:
            super().after_step(t,queues,r)

    def finish(self):
        for sensor in self.sensors.values():
            sensor.finish()
        return super().finish()


class Playback(Dual,Replay):
    policy_name = "dual"


def run(job):
    dest,t = job
    if t==1408:
        path = source("reference",0)
    else:
        root = ROOT/"runs/phase27-27stxiwr"
        obj = read(root/f"{t}.json")
        path = root/obj["folder"]
        require(all(digest(path/f)==h for f,h in obj["hashes"].items()),"Evidence")
    m = read(path/"manifest.json")
    r = evaluate(dest,path/f"surge-{t}.rou.xml",10000+t,"dual",6000,Playback(path))
    out = dest/r["folder"]
    require(all(r[k]==m[k] for k in ("inputs","config","seed","sumo","arguments","unfinished",
            "teleports","collision_samples")) and trips(path)==trips(out),"Replay")
    for f in ("signals.csv","queues.csv"):
        require(digest(out/f)==digest(path/f),"Trajectory")
    return dict(trace=t,folder=out.name,hashes={f:digest(out/f) for f in
        ("manifest.json","signals.csv","queues.csv","trips.xml","J1/monitor.csv","J2/monitor.csv")})


def main():
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="dev28-"))
    print(dest,flush=True)
    with ProcessPoolExecutor(4) as pool:
        rows = list(pool.map(run,[(dest,t) for t in (1408,1621,1626,1647,*range(1600,1608))]))
    save(dest/"results.json",rows)


if __name__=="__main__":
    main()
