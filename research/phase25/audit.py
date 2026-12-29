"""Cross-check per-vehicle mass balance, green service and conflict occupancy."""
import sys
from itertools import groupby
from research.phase25.replay import (Path,ET,csv,ROOT,SOURCE,ROUTE,source,trips,read,
                                     require,tempfile,digest,save,export)


def account(scheduled,entered,finished):
    require(finished<=entered<=scheduled,"Vehicle sets")
    return dict(arrived=len(finished),on_road=len(entered-finished),pending=len(scheduled-entered))


def positions(path):
    s = ET.parse(path)
    vehicles = {x.get("id"):x for x in s.findall("vehicle")}
    return {i:(lane.get("id"),float(vehicles[i].get("pos").split()[0]),
               float(vehicles[i].get("speed").split()[0]))
            for lane in s.findall("lane") for i in lane[0].get("value").split()}


def load(path):
    with path.open() as fp:
        return list(csv.DictReader(fp))


def service(rows,start):
    require(len(rows)>start and all(int(x["t"])==i for i,x in enumerate(rows)),"Clock")
    for idx in range(12):
        green = [r["state"][idx] in "gG" for r in rows[start:]]
        runs = [(g,len(list(seq))) for g,seq in groupby(green)]
        yield dict(link=idx,green_s=sum(green),green_starts=sum(g and i>0 for i,(g,n) in enumerate(runs)),
                   max_without_green=max((n for g,n in runs if not g),default=0))


def main(replay,probe):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="audit25-"))
    print(dest)
    proof = read(replay/"verified.json")
    out = replay/proof["folder"]
    require(proof["code"]==digest(Path(__file__).with_name("replay.py")),"Replay version")
    for f,h in proof["snapshots"].items():
        require(digest(out/f)==h,"Snapshot")
    info = read(probe/"verified.json")
    require(info["results"]==digest(probe/"probes.csv") and
            info["code"]==digest(Path(__file__).with_name("probe.py")),"Probe")
    paths = {f"{label}-{act}":source(label,act) for label in ("reference","alternative") for act in (0,1)}
    base = paths["reference-0"]
    require(digest(SOURCE/"results.json")==read(SOURCE/"complete.json")["results"],"Results")
    require(trips(out)==trips(base) and all(digest(out/f)==digest(base/f)
            for f in ("queues.csv","signals.csv")),"Replay")
    signal = load(base/"signals.csv")
    cases,greens = [],[]
    probes = load(probe/"probes.csv")
    for x in probes:
        paths[x["folder"]] = probe/x["folder"]
    ref = read(base/"manifest.json")
    for label,path in paths.items():
        m = read(path/"manifest.json")
        require(all(m[k]==ref[k] for k in ("inputs","config","seed","arguments","sumo"))
                and m["collision_samples"]==m["teleports"]==0,"Matching")
        rows = load(path/"signals.csv")
        queues = load(path/"queues.csv")
        require(rows[:2032]==signal[:2032] and queues[:1016]==load(base/"queues.csv")[:1016],"History")
        if label.startswith("probe"):
            _,t,n,_ = label.split("-")
            t,n = int(t),int(n)
            require(rows[:2*t]==signal[:2*t],"Timing")
            for x in rows:
                i = int(x["t"])
                j = x["light"]
                expected = i if j=="J2" or i<t else max(t-1,i-n)
                require(x["state"]==signal[2*expected+int(j=="J2")]["state"],"Shifted phase")
        data = trips(path)
        ids = {x.get("id") for x in ET.parse(path/ROUTE).findall("vehicle")}
        entered = {x["id"] for x in data if float(x["depart"])>=0}
        done = {x["id"] for x in data if float(x["arrival"])>=0}
        counts = account(ids,entered,done)
        require(len(ids)==m["scheduled"] and len(entered)==m["departed"] and
                len(done)==m["arrived"] and len(ids-done)==m["unfinished"],"Accounting")
        last = max(float(x["arrival"]) for x in data)
        q = [tuple(int(v) for k,v in x.items() if k!="end_s") for x in queues]
        cases.append(dict(case=label,**counts,end=m["end_s"],last_arrival=last,
            last_entry=max(float(x["depart"]) for x in data),final_halted=sum(q[-1]),
            unchanged_from=2+max((i for i,x in enumerate(q) if x!=q[-1]),default=-1),
            delay=m.get("mean_delay_s"),p95=m.get("p95_delay_s"),stopped=m.get("mean_stopped_s"),
            worst_origin=m.get("worst_origin_mean_s"),p95_queue=m["p95_network_queue"],
            horizon=m["arrived_at_horizon"],collisions=m["collision_samples"],teleports=m["teleports"]))
        if path==base:
            final = positions(out/"s6000.xml")
            require(set(final)==entered-done and all(z[2]==0 for z in final.values()),"Stationary")
            for j in ("J1","J2"):
                greens.extend(dict(light=j,**r) for r in service([x for x in rows if x["light"]==j],int(last)+1))
    net = ET.parse(out/"network2.net.xml")
    conflicts = []
    timeline = []
    for name in proof["snapshots"]:
        state = positions(out/name)
        t = int(name[1:-4])
        lanes = [x[0] for x in state.values()]
        timeline.append(dict(second=t,active=len(state),to_J1=lanes.count("-E1_0"),to_J2=lanes.count("E1_0"),
            internal_J1=" ".join(sorted(i for i,v in state.items() if v[0].startswith(":J1"))),
            moving=sum(v[2]>0 for v in state.values())))
        if t>=1650:
            require(all(state[i]==v for i,v in final.items() if v[0].startswith(":J1")),"Jam signature")
    for i,(lane,pos,speed) in final.items():
        if lane.startswith(":J1"):
            conn = net.find(f"connection[@via='{lane}']")
            via = net.find(f"connection[@from='{lane[:-2]}']").get("via")
            foes = net.find(f"junction[@id='{via}']").get("intLanes").split() if via else []
            conflicts.append(dict(vehicle=i,lane=lane,origin=conn.get("from"),exit=conn.get("to"),
                pos=pos,length=net.find(f".//lane[@id='{lane}']").get("length"),
                occupied_conflicts=" ".join(sorted(k for k,v in final.items() if v[0] in foes))))
    for filename,rows in (("cases",cases),("green",greens),("conflicts",conflicts),
                          ("timeline",sorted(timeline,key=lambda x:x["second"]))):
        export(dest/(filename+".csv"),rows)
    save(dest/"audit.json",dict(code=digest(Path(__file__)),source=proof,probe=info))


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
