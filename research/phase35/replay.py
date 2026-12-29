"""One no-extension counterfactual for Phase 34 trace 1948."""
from pathlib import Path
import tempfile
import shutil
from research.phase34.collect import ROOT,study,save,read,require,digest,run
from research.phase31.audit import verify_timing

SRC = ROOT/"runs/phase34-37r63fkb"


def evidence(t,arm):
    require(t in (1943,1948) and arm in ("cutoff","full"),"Panel")
    done = read(SRC/"complete.json")
    require(all(digest(SRC/f)==h for f,h in done["hashes"].items()),"Source")
    obj = read(SRC/arm/f"{t}-traffic.json")
    require(dict(obj,window=arm) in read(SRC/"results.json"),"Assignment")
    path = SRC/arm/obj["folder"]
    require(all(digest(path/f)==h for f,h in obj["hashes"].items()),"Hash")
    require(digest(path/obj["route"])==obj["sha"],"Demand")
    return path


def verify(base,extended,t,j):
    a,b = [read(p/"manifest.json") for p in (base,extended)]
    require(all(a[k]==b[k] for k in ("inputs","config","seed","scheduled","arguments","sumo","python")),"Matching")
    require(a["adapter"]["trigger"] is None and b["adapter"]["trigger"]["t"]==t
            and b["adapter"]["trigger"]["light"]==j,"Treatment")
    for m in (a,b):
        require(not m["adapter"]["training"] and not m["teleports"] and not m["collision_samples"],"Safety")
        for k in ("J1","J2"):
            agent = m["adapter"][k]
            require(agent["before"]==agent["after"]==a["adapter"][k]["before"] and
                    agent["epsilon_end"]==agent["random_actions"]==0,"Frozen")
    verify_timing(base,extended,b,(t,j))


def main():
    old = evidence(1948,"cutoff")
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase35-"))
    print(dest,flush=True)
    case, = [dict(c,arm="original") for c in read(SRC/"design.json") if c["trace"]==1948]
    (dest/"cutoff").mkdir()
    shutil.copyfile(old/case["route"],dest/"cutoff"/case["route"])
    save(dest/"design.json",dict(code=digest(Path(__file__)),case=case,base="990287a",
                                 source=digest(SRC/"results.json")))
    study.prior.setup()
    obj = run(dest,case,"cutoff")
    base = dest/"cutoff"/obj["folder"]
    for arm in ("cutoff","full"):
        verify(base,evidence(1948,arm),789,"J2")
    save(dest/"verified.json",obj)


if __name__=="__main__":
    main()
