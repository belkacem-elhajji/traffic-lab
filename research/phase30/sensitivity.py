"""Descriptive timing sensitivity. Use baseline traces as units."""
import sys
import tempfile
from pathlib import Path
from research.phase30.match import ARMS,ROOT,load
from research.phase29.audit import export,paired


def same_shifts(x):
    return all(x["warning_shift_"+j]==x["no_warning_shift_"+j] for j in ("J1","J2"))


def groups(data):
    for arm in ARMS:
        rows = [r for r in data if r["panel"]=="match1" and r["arm"]==arm and r["failed"]=="False"]
        for title,keep in (("earlier",lambda r:int(r["no_warning_t"])<int(r["warning_t"])),
                           ("later",lambda r:int(r["no_warning_t"])>int(r["warning_t"])),
                           ("same_shift",same_shifts),
                           ("both_changed",lambda r:r["warning_changed"]==r["no_warning_changed"]=="True")):
            g = [r for r in rows if keep(r)]
            result = dict(arm=arm,group=title,n=len(g))
            for k in ("burden","mean_delay_s"):
                values = [float(r["difference_"+k]) for r in g if r["difference_"+k]]
                result["n_"+k] = len(values)
                result[k],result[k+"_low"],result[k+"_high"] = paired(values)
            yield result


if __name__=="__main__":
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="sensitivity30-"))
    print(dest)
    export(dest/"sensitivity.csv",list(groups(load(Path(sys.argv[1])/"paired.csv"))))
