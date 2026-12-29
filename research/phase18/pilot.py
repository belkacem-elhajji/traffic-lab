"""Training traffic only. Replay identical histories, intervene once, resume pressure."""
from concurrent.futures import ProcessPoolExecutor
from hashlib import sha256
from pathlib import Path
import tempfile
import time
import xml.etree.ElementTree as ET

from research.baseline import digest
from research.evaluate import evaluate, save
from research.gate import check
from research.phase6.pilot import Trial, configure
from research.phase7.branches import SOURCE, prefix
from research.phase16.branches import PressureProbe
from research.phase16.core import features, gap
from research.phase13.replay import RUN
from research.reporting.phase5 import read, require
from research.signals import Request
from research.train import LIMIT, Pair, timeout_only
from research.verify_replay import verify_intervals


def eligible(t, state, start):
    return start <= t < 1300 and state[-1] == 0 and sum(features(state)[::3]) >= 10


def snapshot(conn, path):
    conn.simulation.saveState(str(path))
    # Exclude the dated command-line comment with per-run paths.
    return sha256(ET.tostring(ET.parse(path).getroot())).hexdigest()


class Congestion(PressureProbe):
    def start(self, c, out, groups):
        self.conn = c
        super().start(c, out, groups)

    def choose(self, j, state, request):
        self.calls[j] += 1
        a = int(request == Request.SWITCH)
        phase = 0 if state[12] else 2
        key = f"{j}-{phase}"
        start = 400 if (int(j[-1])+phase//2+self.case["order"])%2 else 800
        if key not in self.found and eligible(self.t,state,start) and self.flip in (None,key):
            self.found[key] = dict(t=self.t, light=j, phase=phase, start=start,
                idx=len(self.samples[j]), pressure=a, gap=gap(state),
                stopped=sum(features(state)[::3]), state=state,
                snapshot=snapshot(self.conn,self.out/(key+".xml")))
            if key == self.flip:
                return 1-a
        return a

    def finish(self):
        return dict(Trial.finish(self),anchors=self.found)


def run(folder, c):
    route = SOURCE/c["route"]
    require(c["split"]=="train" and 1000<=c["trace"]<1030 and digest(route)==c["sha"],"Demand")

    def simulate(key):
        trial = Congestion(route,Pair(11),"validation",0,250)
        trial.case,trial.flip = c,key
        trial.policy_name = "pressure18" if key is None else "flip18-"+key
        r = evaluate(folder,route,c["seed"],trial.policy_name,LIMIT,trial)
        require(r["status"]=="ok" or timeout_only(r),"Unexpected failure")
        if r["status"]=="ok":
            verify_intervals(folder/r["folder"],r)
        return r

    base = simulate(None)
    pairs = []
    for key,anchor in base["adapter"]["anchors"].items():
        other = simulate(key)
        for field in ("scheduled","inputs","config","code","arguments","sumo","python","seed"):
            require(base[field]==other[field],"Unpaired "+field)
        require(other["adapter"]["anchors"]=={key:anchor},"Snapshot or decision mismatch")
        left,right = [folder/r["folder"] for r in (base,other)]
        for name,n in (("signals.csv",2*anchor["t"]),("queues.csv",anchor["t"])):
            require(prefix(left/name,n)==prefix(right/name,n),"History")
        hold,switch = (right,left) if anchor["pressure"] else (left,right)
        for action,path in enumerate((hold,switch)):
            x = read(path/(anchor["light"]+"-intervals.json"))[anchor["idx"]]
            require(x["state"]==list(anchor["state"]) and x["action"]==action and
                    x["seconds"]==(1,33)[action],"Intervention")
        pairs.append(dict(trace=c["trace"],regime=c["regime"],**anchor,
                          hold=hold.name,switch=switch.name))
    print(c["trace"],len(pairs),flush=True)
    return dict(trace=c["trace"],base=base["folder"],pairs=pairs)


def main():
    start = time.monotonic()
    configure()
    folder = Path(tempfile.mkdtemp(dir=RUN,prefix="phase18-"))
    print(folder,flush=True)
    cases = [dict(x,trace=x["demand"],sha=x["sha256"],order=x["index"]//3)
             for x in read(SOURCE/"plan.json")["cases"]
             if x["split"]=="train" and x["regime"] in ("directional","surge")]
    require(len(cases)==20,"Grid")
    save(folder/"design.json",dict(cases=cases,code=digest(Path(__file__)),base="e54752f",
        target="lower mean timeLoss + departDelay through clearance, equal pair weights",
        rewards="stopped+pending, stopped only, outstanding demand; gamma .995/.999/1; 120/240/full",
        comparison="paired sign agreement and excess delay, half credit for reward ties",
        selection="first congested legal age 30 per light and phase from 400 or 800 through 1299"))
    check(folder)
    with ProcessPoolExecutor(5,initializer=configure) as pool:
        results = list(pool.map(run,[folder]*len(cases),cases))
    save(folder/"results.json",results)
    save(folder/"complete.json",dict(seconds=time.monotonic()-start,design=digest(folder/"design.json"),
                                    results=digest(folder/"results.json")))


if __name__=="__main__":
    main()
