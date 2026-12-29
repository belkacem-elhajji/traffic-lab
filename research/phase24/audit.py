"""Verify every assignment and export isolated branch and sequence files."""
import csv
import gzip
from hashlib import sha256
import json
from pathlib import Path
import sys
import tempfile
import time
import xml.etree.ElementTree as ET
import numpy as np
import torch

from research.baseline import digest
from research.evaluate import save
from research.phase9.sensitivity import decode
from research.phase12.audit import outcome
from research.phase16.core import gap,bins,controls
from research.phase18.censor import ledger
from research.phase20.audit import verify_choices
from research.phase24.collect import POLICIES,LIGHTS,RUN,configure,models,weights,eligible,target
from research.phase23.core import CONFIG,transfer,encode_branch,validate_pair
from research.reporting.phase5 import require,read,export

PROBES = tuple(POLICIES.values())


def intervention(path,anchor,j,act):
    with (path/"signals.csv").open(newline="") as fp:
        rows = [r for r in csv.DictReader(fp) if int(r["t"])==anchor["t"]]
    require(len(rows)==2,"Signal pair")
    own = next(r for r in rows if r["light"]==j)
    require(own["legal"]=="hold|switch" and own["requested"]==own["applied"]==("hold","switch")[act]
            and int(own["age_before"])==anchor["age"] and int(own["previous"])==anchor["phase"],"Action")
    return next(r for r in rows if r["light"]!=j)


def audit_branch(src,dest,c,item,act,obj,bank):
    ARM,SEED = POLICIES[item["policy"]]
    path = src/obj["folder"]
    require(all(digest(path/f)==v for f,v in obj["hashes"].items()),"Evidence hash")
    r = read(path/"manifest.json")
    x,j = item["anchor"],item["spec"]["light"]
    tag = dict(key=item["key"],trace=c["trace"],regime=c["regime"],light=j,action=act,folder=path.name)
    info = r["adapter"]
    require(info["arm"]==item["policy"] and info["anchor"]==x and info["forced"]==act and r["seed"]==c["seed"] and
            info["spec"]==item["spec"] and info["training"] is False,"Labels")
    service = dict(**tag,**outcome(path,r,c))
    require(r["collision_samples"]==r["teleports"]==0,"Unsafe run")
    if x is None:
        return service,None,None
    require(sha256(ET.tostring(ET.parse(path/"anchor.xml").getroot())).hexdigest()==x["snapshot"],"Snapshot")
    other = intervention(path,x,j,act)
    future = read(path/"choices.json")
    complete = not r["unfinished"]
    verify_choices(path,future,x["t"],complete)
    for k in LIGHTS:
        a = info[k]
        require(a["before"]==a["after"]==weights(bank[ARM,SEED,k]) and
                a["epsilon_end"]==a["random_actions"]==0,"Frozen")
    from research.phase9.sensitivity import margins
    service["batch_delta"] = sum(int(((margins(bank[ARM,SEED,k],[x[1] for x in future[k]])>0)!=
        torch.tensor([x[2] for x in future[k]],dtype=torch.bool)).sum()) for k in LIGHTS if future[k])
    for arm,s in PROBES:
        service[f"{arm}_{s}"] = sum(transfer(bank[arm,s,k],future[k]) for k in LIGHTS)
    require(service[f"{ARM}_{SEED}"]==0,"Post-anchor mismatch")
    service["free"] = sum(map(len,future.values()))
    service["switches"] = sum(v[2] for seq in future.values() for v in seq)
    raw = read(path/(j+"-intervals.json"))[x["idx"]:]
    require(raw[0]["state"]==x["state"] and raw[0]["action"]==act and
            raw[0]["seconds"]==(1,33)[act],"Initial interval")
    series = {k:v[x["t"]:] for k,v in ledger(path,c["route"],r).items()}
    windows = encode_branch(raw,series,complete)
    sequence = dict(**tag,start=x["t"],end=r["end_s"],terminal=complete,initial=x["state"],
                    choices=future,counts={k:np.rint(-100*v).astype(int).tolist() for k,v in series.items()})
    filename = item["key"]+f"-{act}.json.gz"
    with gzip.open(dest/"sequences"/filename,"xt",encoding="utf-8",compresslevel=3) as fp:
        json.dump(sequence,fp,allow_nan=False,separators=(",",":"))
    branch = dict(action=act,unfinished=r["unfinished"],sequence=filename,windows=windows,
                  delay=r.get("mean_delay_s") if complete else None,completion=service["completion_pct"])
    return service,branch,other


@torch.inference_mode()
def main(src,label,live=False):
    ARM,SEED = POLICIES[label]
    configure()
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=RUN,prefix="dataset24-"+label+"-"))
    print(dest,flush=True)
    (dest/"sequences").mkdir()
    bank = models()
    design = read(src/"design.json")
    require(design["code"]==digest(Path(__file__).with_name("collect.py")),"Collector")
    cases = design["cases"]
    require(len(cases)==len({c["sha"] for c in cases})==30,"Demand grid")
    logs,accepted,rejected,items = [],[],[],[]
    for c in cases:
        require(c["split"]=="train" and digest(src/c["route"])==c["sha"],"Route")
        for j in LIGHTS:
            path = src/f'{c["trace"]}-{j}-{label}.json'
            if live:
                while not path.exists() or time.time()-path.stat().st_mtime<1:
                    require(time.monotonic()-start<1800,"Incomplete pilot")
                    time.sleep(2)
            item = read(path)
            items.append(item)
            x = item["anchor"]
            require(item["policy"]==label and item["trace"]==c["trace"] and item["spec"]==target(c["trace"]-1400,j),"Preassigned target")
            rec = dict(policy=label,key=item["key"],trace=c["trace"],regime=c["regime"],light=j,
                       route_sha=c["sha"],sumo_seed=c["seed"],branches=[])
            others = []
            for act,obj in enumerate(item["history"]):
                service,branch,other = audit_branch(src,dest,c,item,act,obj,bank)
                logs.append(service)
                if branch:
                    rec["branches"].append(branch)
                    others.append(other)
            if not x:
                rejected.append(dict(**rec,reason="no eligible start"))
                continue
            require(eligible(x["t"],x["state"],item["spec"]) and len(others)==2
                    and others[0]==others[1],"Non-target action")
            decode(j,x["state"])
            pressure,actuated = controls(j,x["state"])
            rec.update(x,pressure=pressure,actuated=actuated,group=bins(gap(x["state"])),
                       greedy=bank[ARM,SEED,j].choose(x["state"]))
            if any(b["unfinished"] for b in rec["branches"]):
                rejected.append(dict(**rec,reason="timeout"))
            else:
                validate_pair(rec)
                accepted.append(rec)
        if len(items)%40==0:
            print("Checked",len(items),len(accepted),flush=True)
    if live:
        while not (src/"complete.json").exists():
            require(time.monotonic()-start<1800,"Missing manifest")
            time.sleep(2)
    done = read(src/"complete.json")
    require(all(digest(src/(k+".json"))==done[k] for k in ("results","design"))
            and sorted(items,key=lambda z:z["key"])==[v for v in read(src/"results.json") if v["policy"]==label],"Run integrity")
    for name,data in (("pairs",accepted),("excluded",rejected)):
        with (dest/(name+".jsonl")).open("x") as fp:
            for row in data:
                print(json.dumps(row,separators=(",",":"),allow_nan=False),file=fp)
    export(dest/"service.csv",[dict.fromkeys(set().union(*(x.keys() for x in logs))) | x for x in logs])
    save(dest/"manifest.json",dict(source=done,collector=design["code"],code=digest(Path(__file__)),
        core=digest(Path(__file__).parents[1]/"phase23"/"core.py"),policy=label,config=CONFIG,arm=ARM,seed=SEED,update=750,
        weights={j:weights(bank[ARM,SEED,j]) for j in LIGHTS},accepted=len(accepted),excluded=len(rejected),
        seconds_including_wait=time.monotonic()-start,
        hashes={f.relative_to(dest).as_posix():digest(f) for f in dest.rglob("*") if f.is_file()}))


if __name__=="__main__":
    main(Path(sys.argv[1]),sys.argv[2],"--live" in sys.argv)
