"""Post hoc overlap at the two preventable decisions. No fitting."""
import sys
import tempfile
from pathlib import Path
from research.phase25.audit import load
from research.phase26.collect import ROOT,require,export


def screen(rows,cutoffs,clock=None):
    hits = {}
    for r in rows:
        if clock and (r["phase"],r["age"])!=clock:
            continue
        if all(int(r[k])>=v for k,v in cutoffs.items()):
            key = (r["trace"],r["policy"],r["action"])
            hits.setdefault(key,int(r["t"]))
    when = hits.pop(("1408","reference","0"),None)
    return dict(first=when,false_runs=len(hits),false_traces=len({k[0] for k in hits}))


def main(src):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="overlap26-"))
    print(dest)
    rows = load(src/"decisions.csv")
    require(len({(r["trace"],r["policy"],r["action"]) for r in rows})==40,"Panel")
    checks = []
    for t in (1578,1611):
        x, = [r for r in rows if int(r["unfinished"]) and int(r["t"])==t]
        for keys in ("q down","gap one two","q down gap one two"):
            limits = {k:int(x[k]) for k in keys.split()}
            checks.append(dict(t=t,signals=keys,**screen(rows,limits,(x["phase"],x["age"]))))
    export(dest/"overlap.csv",checks)
    rows_out = []
    for q in (60,70,80):
        for down in (10,15,20):
            for gap in (5,10,15):
                limits = dict(q=q,down=down,gap=gap,one=30,two=10)
                rows_out.append(dict(**limits,**screen(rows,limits)))
    export(dest/"sensitivity.csv",rows_out)


if __name__=="__main__":
    main(Path(sys.argv[1]))
