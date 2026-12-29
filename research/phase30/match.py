"""Within-demand risk-set comparisons. No outcome fields enter selection."""
from pathlib import Path
from research.phase29.collect import SRC,ROOT,ARMS,timetable,load,digest,require,read
from research.phase28.core import geometry,features

WARN = ROOT/"runs/phase29-pa9ppu7_"


def stage(t):
    return sum(t>=x for x in (375,1125,1500))


def alarms(path,j,end):
    lanes,foes = geometry(path/"network2.net.xml",j)
    dwell = {}
    out = set()
    for r in load(path/j/"monitor.csv")[:end]:
        dwell = {k:dwell.get(k,0)+1 for k in r["occupants"].split()}
        if int(r["gap"])>=10 and features(dwell,lanes,foes)[1]>=10:
            out.add(int(r["t"]))
    return out


def describe(path,t,j):
    sig = load(path/"signals.csv")
    q = load(path/"queues.csv")
    local = ("-E1_0","E0_0","-E2_0","-E3_0") if j=="J1" else ("E1_0","-E4_0","-E5_0","-E6_0")
    down = "E1_0" if j=="J1" else "-E1_0"
    def state(i):
        a,b = sig[2*i+int(j=="J2")],sig[2*i+int(j=="J1")]
        require(i==int(a["t"])==int(q[i-1]["end_s"]) and a["light"]==j,"Clock")
        qs = q[i-1]
        return dict(t=i,phase=int(a["previous"]),age=int(a["age_before"]),other=int(b["previous"]),
                    partner=int(b["age_before"]),stage=stage(i),local=sum(int(qs[k]) for k in local),
                    downstream=int(qs[down]),total=sum(int(v) for k,v in qs.items() if k!="end_s"))
    target = state(t)
    own = alarms(path,j,t+300)
    busy = own|alarms(path,"J2" if j=="J1" else "J1",t+300)
    require(t in own,"Warning")
    pool = []
    for i in range(max(t-300,1),min(t+301,len(q))):
        x = state(i)
        if abs(i-t)<30 or not eligible(target,x) or any(v in busy for v in range(i-9,i+1)):
            continue
        pool.append(x)
    return target,sorted(pool,key=lambda x:(distance(target,x),x["t"]))


def eligible(a,b):
    return (a["phase"]==b["phase"] and 30<=b["age"]<60 and b["other"] in (0,2)
            and max(0,30-b["partner"])+b["age"]<=60)


def distance(a,b):
    return (sum(((a[k]-b[k])/scale)**2 for k,scale in
              (("t",150),("age",5),("partner",10),("local",15),("downstream",8),("total",25)))
            +4*(a["other"]!=b["other"])+4*(a["stage"]!=b["stage"]))


def pairs():
    done = read(WARN/"complete.json")
    require(all(digest(WARN/k)==h for k,h in done["hashes"].items()),"Phase 29")
    for c in read(WARN/"design.json")["cases"]:
        if c["panel"]=="first" and c["arm"]=="extend":
            a,pool = describe(SRC/c["base"],c["t"],c["light"])
            yield c,a,pool


if __name__=="__main__":
    for c,a,pool in pairs():
        print(c["trace"],a["t"],len(pool),pool[0]["t"] if pool else None,
              round(distance(a,pool[0]),2) if pool else None,flush=True)
        if c["trace"] in (1709,1739,1758):
            print(a,pool[:2])
