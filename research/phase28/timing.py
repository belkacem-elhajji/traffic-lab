"""Secondary timing check relative to last observed local discharge."""
from pathlib import Path
import tempfile
import sys
from research.phase28.audit import ROOT,load,read,export,require,digest


def main(src,audit):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="timing28-"))
    print(dest)
    require(digest(src/"results.json")==read(audit/"audit.json")["source"],"Source")
    paths = {str(r["trace"]):src/r["folder"] for r in read(src/"results.json")}
    rows = []
    for r in load(audit/"lights.csv"):
        if not r["onset"] or r["rule"]!="persistent":
            continue
        path = paths[r["trace"]]
        mon = load(path/r["light"]/"monitor.csv")
        last = max(int(v["t"]) for v in mon if int(v["flow"]))
        onset = int(r["onset"])
        timely = onset-int(r["lead"]) if r["lead"] else None
        rows.append(dict(trace=r["trace"],light=r["light"],mode=r["mode"],onset=onset,
            last_exit=last,first_alarm=r["first"],timely_alarm=timely,lead=r["lead"],
            lead_vs_last_exit=last-timely if timely else None))
    if rows:
        export(dest/"timing.csv",rows)


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
