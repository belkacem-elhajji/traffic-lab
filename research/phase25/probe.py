"""Perturb just one green, then resume the recorded phase sequence."""
from research.phase25.replay import Replay,source,ROUTE,ROOT,Request,read,save,digest,require,evaluate,Path,tempfile,export
from research.phase7.branches import prefix


class Shift(Replay):
    def __init__(self,path,start,extra):
        super().__init__(path)
        self.policy_name = f"probe-{start}-{extra}"
        self.start_at,self.extra = start,extra
        require(self.plan[start,"J1"]==Request.SWITCH and 1<=extra<=30,"Shift")

    def act(self,j,clock,queues,counts,request):
        if j=="J1" and self.t>=self.start_at:
            if self.t<self.start_at+self.extra:
                return Request.HOLD
            return self.plan[self.t-self.extra,j]
        return super().act(j,clock,queues,counts,request)


def main():
    path = source("reference",0)
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="timing25-"))
    print(dest,flush=True)
    rows = []
    for t,extra in ((1578,1),(1578,30),(2040,30)):
        r = evaluate(dest,path/ROUTE,11408,f"probe-{t}-{extra}",6000,Shift(path,t,extra))
        out = dest/r["folder"]
        base = read(path/"manifest.json")
        for k in ("inputs","config","seed","sumo","arguments","scheduled"):
            require(r[k]==base[k],k)
        require(not r["teleports"] and not r["collision_samples"] and
                (r["status"]=="ok" or (r.get("end_s")==6000 and r["unfinished"]>0)),"Invalid run")
        for name,n in (("signals.csv",2*t),("queues.csv",t)):
            require(prefix(path/name,n)==prefix(out/name,n),"Prehistory")
        rows.append(dict(start=t,extra=extra,**{k:r[k] for k in
            ("folder","status","end_s","arrived","departed","unfinished","wall_s")}))
        export(out/"probe.csv",rows[-1:])
    export(dest/"probes.csv",rows)
    save(dest/"verified.json",dict(code=digest(Path(__file__)),results=digest(dest/"probes.csv")))


if __name__=="__main__":
    main()
