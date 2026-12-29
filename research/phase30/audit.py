"""Audit assignments and paired outcomes, keeping all censored branches."""
from pathlib import Path
import tempfile
import sys
import time
import numpy as np
from research.phase30 import collect,match
from research.phase30.match import WARN,ROOT,ARMS,SRC,load,read,require,digest
from research.phase29.audit import check,paired,FIELDS,save,export


def contrast(w,n,close):
    require(all(w[k]==n[k] for k in ("trace","arm","light","scheduled","failed_base")),"Pair")
    row = dict(trace=w["trace"],arm=w["arm"],panel=n["panel"],light=w["light"],
               close=close,failed=w["failed_base"],warning_t=w["t"],no_warning_t=n["t"])
    for name,val in (("warning",w),("no_warning",n)):
        row[name+"_changed"] = val["changed"]
        for j in ("J1","J2"):
            row[name+"_shift_"+j] = val["new_"+j]-val["base_"+j]
    for k in FIELDS:
        require(w["base_"+k]==n["base_"+k],"Original")
        row["original_"+k] = w["base_"+k]
        row["warning_"+k] = w[k]
        row["no_warning_"+k] = n[k]
        row["difference_"+k] = w[k]-n[k] if w[k] is not None and n[k] is not None else None
    return row


def summary(rows):
    for arm in ARMS:
        primary = [r for r in rows if r["arm"]==arm and r["panel"]=="match1"]
        require(len(primary)==len({r["trace"] for r in primary})==42,"Independent traces")
        for cohort in ("failed","recovered","close_recovered","all"):
            group = [r for r in primary if cohort=="all" or (cohort=="failed" and r["failed"])
                     or (cohort=="recovered" and not r["failed"])
                     or (cohort=="close_recovered" and r["close"] and not r["failed"])]
            result = dict(arm=arm,cohort=cohort,n=len(group))
            for kind in ("original","warning","no_warning"):
                result[kind+"_cleared"] = sum(not r[kind+"_unfinished"] for r in group)
                result[kind+"_unfinished"] = sum(r[kind+"_unfinished"] for r in group)
                if kind!="original":
                    result[kind+"_changed"] = sum(r[kind+"_changed"] for r in group)
            for k in FIELDS:
                complete = [r for r in group if r["difference_"+k] is not None]
                result[k+"_pairs"] = len(complete)
                for kind in ("original","warning","no_warning"):
                    values = [r[kind+"_"+k] for r in complete if r[kind+"_"+k] is not None]
                    result[kind+"_"+k+"_mean"] = np.mean(values) if len(values)==len(complete)>0 else None
                values = [r["difference_"+k] for r in complete]
                result["diff_"+k],result["lo_"+k],result["hi_"+k] = paired(values)
                result["negative_"+k] = sum(v<0 for v in values)
            yield result


def balance(matches):
    for k in ("t","age","other","partner","stage","local","downstream","total"):
        group = [x for x in matches if x["panel"]=="match1"]
        v = np.array([x["warning_"+k]-x[k] for x in group])
        yield dict(feature=k,equal=int(sum(v==0)),mean_delta=v.mean(),mean_abs=abs(v).mean(),
            max_abs=int(max(abs(v))),median_abs=np.median(abs(v)))


def main(src):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="audit30-"))
    print(dest,flush=True)
    plan = read(src/"design.json")
    require(plan["matcher"]==digest(Path(match.__file__)) and plan["code"]==digest(Path(collect.__file__))
            and plan["matches"]==digest(src/"matches.csv"),"Frozen design")
    matches,cases = collect.plan()
    require(cases==plan["cases"],"Selection")
    flags = {(x["trace"],x["panel"]):x["close"] for x in matches}
    phase28 = read(SRC/"results.json")
    require(digest(SRC/"results.json")==read(SRC/"complete.json")["hashes"]["results.json"],"Origin")
    for x in phase28:
        if (x["trace"],"match1") in flags:
            require(all(digest(SRC/x["folder"]/k)==h for k,h in x["hashes"].items()),"Baseline")
    alerts = {}
    for obj in read(WARN/"results.json"):
        if obj["panel"]=="first":
            alerts[obj["trace"],obj["arm"]] = check(WARN,obj)
    require(len(alerts)==126,"Warnings")
    print("Verified original and warning branches",flush=True)
    objects,rows = [],[]
    start = time.monotonic()
    for c in cases:
        f = src/f'{c["trace"]}-{c["panel"]}-{c["arm"]}.json'
        while not f.exists() or time.time()-f.stat().st_mtime<1:
            require(time.monotonic()-start<1200,"Incomplete")
            time.sleep(2)
        obj = read(f)
        require(all(obj[k]==v for k,v in c.items()),"Assignment")
        objects.append(obj)
        n = check(src,obj)
        require(not n["teleports"] and not n["collision_samples"],"Safety")
        rows.append(contrast(alerts[c["trace"],c["arm"]],n,flags[c["trace"],c["panel"]]))
    done = read(src/"complete.json")
    require(all(digest(src/f)==h for f,h in done["hashes"].items()) and
            sorted(objects,key=lambda x:(x["trace"],x["panel"],x["arm"]))==read(src/"results.json"),"Integrity")
    export(dest/"paired.csv",rows)
    export(dest/"summary.csv",list(summary(rows)))
    export(dest/"balance.csv",list(balance(matches)))
    save(dest/"audit.json",dict(code=digest(Path(__file__)),source=done,originals=42,
         warnings=len(alerts),no_warning=len(rows)))


if __name__=="__main__":
    main(Path(sys.argv[1]))
