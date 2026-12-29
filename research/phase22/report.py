"""Support and scale by unique replay start and by realized Phase 15 draw."""
from pathlib import Path
import tempfile
import sys
import numpy as np
from research.baseline import digest
from research.evaluate import save
from research.phase9.report import read_rows,grouped
from research.phase22.audit import RUN,CONFIG
from research.reporting.phase5 import require,read,export


def moments(x,w):
    return float(np.sqrt(np.average(x*x,weights=w)))


def main(src):
    dest = Path(tempfile.mkdtemp(dir=RUN,prefix="analysis22-"))
    print(dest)
    require(digest(src/"starts.csv")==read(src/"audit.json")["starts"],"Raw audit")
    rows = read_rows(src/"starts.csv")
    scales,coverage = [],[]
    for fields in ([],["regime"],["seed","light"],["episode"],["action"]):
        for label,g in grouped(rows,fields):
            for basis in ("unique","draws"):
                def col(k):
                    return np.array([r[k] for r in g])
                w = col("draws").astype(int) if basis=="draws" else np.ones(len(g),int)
                meta = dict(group="+".join(fields) or "all",level="-".join(map(str,label.values())) or "all",
                            basis=basis,n=int(w.sum()))
                for name in CONFIG:
                    x = -col(name+"_prefix")
                    base = -col("original_prefix")
                    require(x.min()>=-1e-7,"Positive reward")
                    scales.append(dict(**meta,arm=name,mean=np.average(x,weights=w),
                        rms=moments(x,w),p95=np.percentile(np.repeat(x,w),95),maximum=x.max(),
                        divisor=moments(x,w)/moments(base,w),weight=np.average(col(name+"_weight"),weights=w)))
                for name in ("original","long"):
                    def v(k):
                        return col(name+"_"+k)
                    def total(k):
                        return v("own_"+k)+v("other_"+k)
                    full = v("short")==0
                    active = v("terminal")==0
                    require(np.all(full|~active),"Early bootstrap")
                    d = dict(**meta,arm=name,full=int(w@full),active=int(w@active),
                             terminal=int(w@(~active)),elapsed=np.average(v("seconds"),weights=w),
                             decisions=np.average(total("total"),weights=w),
                             explored=(w@total("explored"))/(w@total("total")),
                             full_own=np.average(v("own_total"),weights=w*full) if full.any() else None,
                             full_other=np.average(v("other_total"),weights=w*full) if full.any() else None)
                    for k in ("initial","uniform","balanced"):
                        mismatch = total(k)
                        d[k+"_rate"] = (w@mismatch)/(w@total("total"))
                        d[k+"_full_mean"] = np.average(mismatch,weights=w*full) if full.any() else None
                        d[k+"_full_joint_match"] = int(w@(full & (mismatch==0)))
                        d[k+"_full_own_match"] = int(w@(full & (v("own_"+k)==0)))
                        d[k+"_all_match"] = int(w@(mismatch==0))
                    coverage.append(d)
    export(dest/"coverage.csv",coverage)
    export(dest/"scale.csv",scales)
    save(dest/"audit.json",dict(code=digest(Path(__file__)),source=digest(src/"audit.json")))


if __name__=="__main__":
    main(Path(sys.argv[1]))
