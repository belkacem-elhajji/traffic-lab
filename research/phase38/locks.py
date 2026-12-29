"""Identify the eventual trapped vehicles retrospectively, never as policy inputs."""
from research.phase38.diagnose import (SRC,OLD,ROOT,Path,ET,tempfile,require,geometry,load,
    read,digest,export,save,ARMS)
from research.phase25.replay import trips


def streak(mon,item):
    k = len(mon)
    while k and item in mon[k-1]["occupants"].split():
        k -= 1
    return k+1


def main():
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="locks38-"))
    print(dest,flush=True)
    require(digest(SRC/"results.json")==read(OLD/"audit.json")["source"]["hashes"]["results.json"],"Source")
    objs = {(o["trace"],o["arm"]):o for o in read(SRC/"results.json")}
    records = []
    for trace,failed,j in ((1520,5,"J2"),(1524,0,"J1")):
        obj = objs[trace,failed]
        p = SRC/obj["folder"]
        t = read(p/"manifest.json")["adapter"]["trigger"]["t"]
        net = p/"network2.net.xml"
        lanes,foes = geometry(net,j)
        moves = {x.get("via"):x.get("from")+">"+x.get("to") for x in ET.parse(net).findall("connection")
                 if x.get("via")}
        mon = load(p/j/"monitor.csv")
        trapped = {i.split("=")[1]:i.split("=")[0] for i in mon[-1]["occupants"].split()}
        for d in ARMS:
            o = objs[trace,d]
            path = SRC/o["folder"]
            require(all(digest(path/f)==h for f,h in o["hashes"].items()),"Hash")
            m = load(path/j/"monitor.csv")
            q = load(path/"queues.csv")
            sig = load(path/"signals.csv")
            arr = {v["id"]:v["arrival"] for v in trips(path)}
            for i,lane in trapped.items():
                item = lane+"="+i
                start = streak(mon,item)
                k = start-1
                seen = [int(x["t"]) for x in m if item in x["occupants"].split()]
                records.append(dict(trace=trace,light=j,duration=d,vehicle=i,lane=lane,
                    movement=moves[lane],conflicts=" ".join(b for b,l in trapped.items()
                        if (lanes[lane],lanes[l]) in foes),failed_arm_entry=start,
                    on_same_lane_at_entry=item in m[k]["occupants"].split(),
                    first_seen=seen[0] if seen else None,seconds_on_lane=len(seen),arrival=arr.get(i),
                    phase_at_entry=sig[2*k+int(j=="J2")]["actual"],down_at_entry=q[k]["-E1_0" if j=="J2" else "E1_0"],
                    elapsed=start-t))
    export(dest/"trapped.csv",records)
    save(dest/"locks.json",dict(code=digest(Path(__file__)),source=digest(SRC/"results.json")))


if __name__=="__main__":
    main()
