"""Calibrate trigger frequency on old signals and queues only."""
from pathlib import Path
from research.phase28.core import geometry,features
from research.phase25.audit import load
from research.phase29.collect import SRC,read,require,digest
from research.signals import LIGHTS,validate_network

END = 2100


def score(groups,j,phase,q):
    def pressure(p):
        return sum(3*int(q[k])-sum(int(q.get(d,0)) for d in ds) for k,ds in groups[j,p].items())
    return pressure(phase)-pressure(2-phase)


def alert(m,geo):
    return int(m["gap"])>=10 and features(m["dwell"],*geo)[1]>=10


def target(peaks,n):
    choices = sorted(set(peaks))
    return min(choices,key=lambda v:(abs(sum(x>=v for x in peaks)-n),-v))


def scan(path):
    net = path/"network2.net.xml"
    groups = validate_network(net)
    queues = load(path/"queues.csv")
    sig = load(path/"signals.csv")
    events = []
    for z,j in enumerate(LIGHTS):
        geo = geometry(net,j)
        dwell = {}
        for t,m in enumerate(load(path/j/"monitor.csv")[:END],1):
            dwell = {k:dwell.get(k,0)+1 for k in m["occupants"].split()}
            if t>=len(queues):
                break
            s = sig[2*t+z]
            if s["age_before"]!="30" or s["applied"]!="switch":
                continue
            require(int(s["t"])==int(m["t"])==int(queues[t-1]["end_s"])==t and s["light"]==j,"Clock")
            value = score(groups,j,int(s["previous"]),queues[t-1])
            events.append((t,j,value,alert(dict(gap=m["gap"],dwell=dwell),geo)))
    return sorted(events)


def calibrate():
    require(digest(SRC/"results.json")==read(SRC/"complete.json")["hashes"]["results.json"],"Old panel")
    logs = []
    for x in read(SRC/"results.json"):
        path = SRC/x["folder"]
        require(1700<=x["trace"]<1760 and all(digest(path/k)==x["hashes"][k] for k in
            ("signals.csv","queues.csv","J1/monitor.csv","J2/monitor.csv")),"Calibration")
        logs.append(scan(path))
    n = sum(any(e[3] for e in events) for events in logs)
    peaks = [max(e[2] for e in events) for events in logs]
    threshold = target(peaks,n)
    return dict(threshold=threshold,warning=n,traffic=sum(v>=threshold for v in peaks),n=len(logs))


if __name__=="__main__":
    print(calibrate())
