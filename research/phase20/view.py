"""Portable, offline paired-decision viewer. No external dependencies."""
from pathlib import Path
import tempfile
import json
import sys
from research.baseline import digest
from research.phase9.report import read_rows
from research.phase13.replay import RUN
from research.phase19.audit import SRC
from research.phase20.report import OLD
from research.reporting.phase5 import require, read


def main(src):
    dest = Path(tempfile.mkdtemp(dir=RUN,prefix="viewer20-"))
    print(dest)
    require(digest(src/"branches.csv")==read(src/"audit.json")["branches"],"Audit")
    cases = {f'{x["trace"]}-{x["light"]}-{x["phase"]}':dict(t=x["t"],n=x["stopped"],regime=x["regime"])
             for b in read(SRC/"results.json") for x in b["pairs"]}
    payload = {}
    fields = ("unfinished","seconds","q","forecast","realized","boot","tail","prefix","backup","actual",
              "mean_delay_s","completion_pct")
    for folder,policy in ((src,"own"),(OLD,"pressure")):
        for x in read_rows(folder/"branches.csv"):
            if x["mode"]!=120 or x["arm"]=="17uniform":
                continue
            k = f'{int(x["trace"])}-{x["light"]}-{int(x["phase"])}'
            name = x["arm"]+"-"+str(int(x["seed"]))
            row = payload.setdefault(name,{}).setdefault(k,{}).setdefault(policy,[None,None])
            row[int(x["action"])] = {f:x.get(f) for f in fields}
    require(len(payload)==20 and len(cases)==80,"Models")
    for group in payload.values():
        require(set(group)==set(cases) and all(all(x[p]) for x in group.values()
                                               for p in ("own","pressure")),"Viewer grid")
    data = json.dumps(dict(cases=cases,models=payload),allow_nan=False,separators=(",",":"))
    html = Path(__file__).with_name("viewer.html").read_text(encoding="utf-8-sig")
    (dest/"decisions.html").write_text(html.replace("__DATA__",data),encoding="utf-8")


if __name__=="__main__":
    main(Path(sys.argv[1]))
