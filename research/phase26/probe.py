"""Check whether delaying the final pre-onset switch changes clearance."""
from research.phase25.probe import Shift,source,ROUTE,ROOT,read,save,digest,require,evaluate,Path,tempfile,export,prefix


def main():
    path = source("reference",0)
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="timing26-"))
    print(dest,flush=True)
    rows = []
    t = 1611
    for extra in (1,30):
        adapter = Shift(path,t,extra)
        r = evaluate(dest,path/ROUTE,11408,adapter.policy_name,6000,adapter)
        out = dest/r["folder"]
        base = read(path/"manifest.json")
        for k in ("inputs","config","seed","sumo","arguments","scheduled"):
            require(r[k]==base[k],k)
        require(not r["teleports"] and not r["collision_samples"] and
                (r["status"]=="ok" or (r.get("end_s")==6000 and r["unfinished"]>0)),"Invalid run")
        for name,n in (("signals.csv",2*t),("queues.csv",t)):
            require(prefix(path/name,n)==prefix(out/name,n),"Prehistory")
        from research.phase25.audit import load
        original = load(path/"signals.csv")
        for x in load(out/"signals.csv"):
            i = int(x["t"])
            j = x["light"]
            expected = i if j=="J2" or i<t else max(t-1,i-extra)
            require(x["state"]==original[2*expected+int(j=="J2")]["state"],"Shifted phase")
        rows.append(dict(start=t,extra=extra,**{k:r[k] for k in
            ("folder","status","end_s","arrived","departed","unfinished","wall_s","collision_samples","teleports")}))
    export(dest/"probes.csv",rows)
    save(dest/"verified.json",dict(code=digest(Path(__file__)),results=digest(dest/"probes.csv")))


if __name__=="__main__":
    main()
