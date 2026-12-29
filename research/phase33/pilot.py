"""Two late-intervention counterfactuals on saved trace 1833."""
from contextlib import contextmanager
from pathlib import Path
import shutil
import tempfile
from research.phase31 import collect as study
from research.phase31.audit import (audit_trace,expected,cal,ROOT,read,save,load,export,digest,require)

SOURCE = ROOT/"runs/phase31-cgjepsnj"
PREDICTED = {"traffic":(2141,"J1"),"warning":(2637,"J2")}


@contextmanager
def full_episode():
    # The same bound gates both online decisions and offline opportunity scans.
    old = cal.END
    try:
        cal.END = study.LIMIT
        yield
    finally:
        cal.END = old


def main():
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="phase33-"))
    print(dest,flush=True)
    require(all(digest(SOURCE/k)==v for k,v in read(SOURCE/"complete.json")["hashes"].items()),"Panel")
    protocol = read(SOURCE/"protocol.json")
    require(digest(Path(study.__file__))==protocol["code"] and digest(Path(cal.__file__))==protocol["logic"]
            and cal.END==2100 and study.LIMIT==6000,"Frozen code")
    old = {x["arm"]:x for x in read(SOURCE/"results.json") if x["trace"]==1833}
    original = old["original"]
    base = SOURCE/original["folder"]
    for arm,x in old.items():
        path = SOURCE/x["folder"]
        require(all(digest(path/k)==h for k,h in x["hashes"].items()),"Evidence")
        m = read(path/"manifest.json")
        require(m["adapter"]["trigger"] is None and m["unfinished"]==430 and
                all(x["hashes"][k]==original["hashes"][k] for k in ("signals.csv","queues.csv")),"Control")
    route = original["route"]
    shutil.copyfile(SOURCE/route,dest/route)
    shutil.copytree(base,dest/base.name)
    save(dest/"design.json",dict(source=digest(SOURCE/"results.json"),base="dc8912f",
         script=digest(Path(__file__)),trace=1833,seed=11833,limit=study.LIMIT,predicted=PREDICTED))
    study.prior.setup()
    objects = {"original":original}
    with full_episode():
        events = cal.scan(base)
        for arm,pred in PREDICTED.items():
            require(expected(events,arm,34)==pred,"Phase 32 prediction")
            case = {k:v for k,v in old[arm].items() if k not in ("hashes","folder")}
            objects[arm] = study.run(dest,case)
        ordered = [objects[a] for a in study.ARMS]
        save(dest/"results.json",ordered)
        rows = audit_trace(dest,ordered)
    require(cal.END==2100,"Restore")
    for row,obj in zip(rows,ordered):
        path = dest/obj["folder"]
        m = read(path/"manifest.json")
        mon = load(path/"J2/monitor.csv")
        queues = load(path/"queues.csv")
        row.update(arrived=m["arrived"],active=m["departed"]-m["arrived"],
                   last_J2_exit=len(mon)-int(mon[-1]["gap"]),final_J2=mon[-1]["occupants"],
                   halted=sum(int(v) for k,v in queues[-1].items() if k!="end_s"))
    export(dest/"comparison.csv",rows)
    print((dest/"comparison.csv").read_text())


if __name__=="__main__":
    main()
