"""Compact seed table and checkpoint provenance for the final models."""
from pathlib import Path
from statistics import mean
import sys
import tempfile
from research.phase41.pilot import ARMS,SEEDS,ROOT,read,save,digest,require,REGIMES
from research.reporting.phase5 import export
from research.phase29.audit import load


def main(src,audit):
    out = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="detail41-"))
    print(out,flush=True)
    require(read(audit/"audit.json")["source"]==digest(src/"complete.json"),"Audit")
    rows = load(audit/"runs.csv")
    probes = load(audit/"probes.csv")
    details,checkpoints = [],[]
    for seed in SEEDS:
        init = []
        for arm in ARMS:
            dest = src/arm
            obj = read(dest/f"{seed}-done.json")
            initial = read(dest/obj["rows"][0]["folder"]/"manifest.json")["adapter"]["weights"]
            init.append(initial)
            checkpoints.append(dict(seed=seed,arm=arm,initial=initial,final=obj["rows"][-1]["after"],
                file=f"{arm}/seed{seed}-30.pt",sha=obj["snapshots"]["30"]))
            for regime in (*REGIMES,"all"):
                def keep(x):
                    return x["seed"]==str(seed) and x["arm"]==arm and regime in ("all",x["regime"])
                vals = [x for x in rows if keep(x) and x["split"]=="validation"]
                data = [x for x in probes if keep(x)]
                def total(k):
                    return sum(int(x[k]) for x in data)
                details.append(dict(arm=arm,seed=seed,regime=regime,
                    failed=sum(int(x["failed"]) for x in vals),
                    delay=mean(float(x["mean_delay_s"]) for x in vals) if all(x["mean_delay_s"] for x in vals) else None,
                    immediate_pct=mean(float(x["immediate"]) for x in vals),
                    longest_pct=mean(float(x["longest"]) for x in vals),
                    matched_switch_pct=100*total("switches")/total("n"),
                    swap_change_pct=100*(total("longer")+total("shorter"))/total("pairs") if total("pairs") else None))
        require(len(set(init))==1,"Initialization")
    require(len({x["initial"] for x in checkpoints})==5,"Independence")
    export(out/"seeds.csv",details)
    export(out/"checkpoints.csv",checkpoints)


if __name__=="__main__":
    main(Path(sys.argv[1]),Path(sys.argv[2]))
