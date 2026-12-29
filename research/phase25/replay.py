"""Read-only signal replay with internal-lane snapshots."""
import csv
from pathlib import Path
import tempfile
import xml.etree.ElementTree as ET
from research.baseline import ROOT,digest
from research.evaluate import evaluate,save
from research.signals import Request
from research.reporting.phase5 import require,read,export

SOURCE = ROOT/"runs/phase24-5z94lei7"
ROUTE = "surge-1408.rou.xml"


def source(label,act):
    item = read(SOURCE/f"1408-J1-{label}.json")
    require(item in read(SOURCE/"results.json"),"Assignment")
    obj = item["history"][act]
    path = SOURCE/obj["folder"]
    for f,h in (obj["hashes"]|read(path/"manifest.json")["inputs"]).items():
        require(digest(path/f)==h,f)
    return path


def trips(path):
    return [v.attrib for v in ET.parse(path/"trips.xml").findall("tripinfo")]


class Replay:
    policy_name = "diagnosis"

    def __init__(self,path):
        with (path/"signals.csv").open() as fp:
            self.plan = {(int(x["t"]),x["light"]):Request(x["requested"]) for x in csv.DictReader(fp)}
        self.t = 0

    def start(self,c,out,groups):
        self.c,self.out = c,out

    def act(self,j,clock,queues,counts,request):
        return self.plan[self.t,j]

    def after_step(self,t,queues,r):
        self.t = t+1
        if self.t in (1016,1300,1500,1600,1650,1700,1750,1800,1818,1838,2000,2033,3000,6000):
            self.c.simulation.saveState(str(self.out/f"s{self.t}.xml"))

    def finish(self):
        return {"training":False}


def main():
    path = source("reference",0)
    base = read(path/"manifest.json")
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase25-"))
    print(dest,flush=True)
    r = evaluate(dest,path/ROUTE,11408,"diagnosis",6000,Replay(path))
    out = dest/r["folder"]
    for k in ("inputs","config","seed","sumo","arguments","end_s","arrived","unfinished","teleports","collision_samples"):
        require(r.get(k)==base[k],k)
    for name in ("signals.csv","queues.csv"):
        require(digest(path/name)==digest(out/name),name)
    require(trips(path)==trips(out),"Trips")
    save(dest/"verified.json",dict(folder=out.name,source=path.name,code=digest(Path(__file__)),
        snapshots={p.name:digest(p) for p in out.glob("s*.xml") if p.stem[1:].isdigit()}))


if __name__=="__main__":
    main()
