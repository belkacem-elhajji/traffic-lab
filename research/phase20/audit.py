"""Independently recheck mappings and score each checkpoint on its own trajectories."""
import csv
from pathlib import Path
import sys
import tempfile
import time
import torch

from research.baseline import digest
from research.evaluate import save
from research.phase6.pilot import configure
from research.phase7.toy import discounted
from research.phase9.exploration import costs
from research.phase12.audit import outcome
from research.phase20.core import endpoint
from research.phase20.pilot import SRC,RUN,LIGHTS,POLICIES,models,compatible
from research.reporting.phase5 import export,read,require


def verify_choices(path,future,t,complete):
    times = {j:[] for j in LIGHTS}
    with (path/"signals.csv").open(newline="") as fp:
        for x in csv.DictReader(fp):
            if int(x["t"])>t and x["legal"]=="hold|switch":
                times[x["light"]].append((int(x["t"]),int(x["applied"]=="switch")))
    for j in LIGHTS:
        require([(v[0],v[2]) for v in future[j]]==times[j],"Free actions")
        seq = read(path/(j+"-intervals.json"))
        if not complete:
            # One unclosed interval is absent on a timeout.
            count = len(future[j])
            if count:
                require(future[j][-1][0]<6000,"Overrun")
                count -= 1
        else:
            count = len(future[j])
        for x,v in zip(seq[len(seq)-count:],future[j][:count],strict=True):
            require(x["state"]==v[1] and x["action"]==v[2],"Decision state")


@torch.inference_mode()
def score(src,c,row,bank):
    x,act = row["anchor"],row["action"]
    meta = {k:x[k] for k in ("trace","regime","light","phase","t","pressure","stopped")}
    j = x["light"]
    outputs = []
    histories = []
    seen = []
    for obj in row["histories"]:
        path = src/obj["folder"]
        for k in ("choices","manifest"):
            require(digest(path/(k+".json"))==obj[k],"Changed history")
        r = read(path/"manifest.json")
        info = r["adapter"]
        require(info["snapshot"]==x["snapshot"] and info["forced"]==act and
                info["time"]==x["t"] and r["seed"]==c["seed"],"Intervention")
        future = read(path/"choices.json")
        verify_choices(path,future,x["t"],not r["unfinished"])
        matched = [tuple(z) for z in obj["matched"]]
        require(compatible(future,matched,bank)==matched,"Policy assignment")
        seen.extend(matched)
        raw = read(path/(j+"-intervals.json"))[x["idx"]:]
        require(raw[0]["state"]==x["state"] and raw[0]["action"]==act and
                raw[0]["seconds"]==(1,33)[act],"Initial action")
        complete = not r["unfinished"]
        require((raw[-1]["successor"] is None)==complete,"Terminal")
        service = outcome(path,r,c)
        if complete:
            rewards = costs(path,c["route"])[x["t"]:]
            require(len(rewards)==sum(z["seconds"] for z in raw),"Elapsed")
            full,short = discounted(rewards),discounted(rewards[:120])
        else:
            full,short = None,None
        hist = dict(**meta,action=act,folder=path.name,**service)
        histories.append(dict(**hist,policies=len(matched),choices=sum(map(len,future.values())),
                              warnings=sum(any(w in line.lower() for w in ("warning","error","collision","teleport"))
                                           for line in (path/"sumo.log").read_text().splitlines())))
        for arm,seed in matched:
            for mode in (["120",arm[-1]] if arm in ("15C","15D") else ["120"]):
                details = endpoint(bank[arm,seed,j],raw,mode,complete)
                if complete:
                    require(abs(details["actual"]-full)<1e-6,"Discounted sum")
                outputs.append(dict(**hist,arm=arm,seed=seed,mode=mode,exact120=short,**details))
    require(sorted(seen)==sorted(POLICIES) and len(outputs)==35,"Coverage")
    return histories,outputs


def main(src,live=False):
    configure()
    start = time.monotonic()
    dest = Path(tempfile.mkdtemp(dir=RUN,prefix="audit20-"))
    print(dest,flush=True)
    require(read(src/"design.json")["source"]==read(SRC/"complete.json"),"Source")
    cases = {c["trace"]:c for c in read(SRC/"design.json")["cases"]}
    anchors = [x for block in read(SRC/"results.json") for x in block["pairs"]]
    bank = models()
    jobs = {}
    histories,outputs = [],[]
    for x in anchors:
        for act in (0,1):
            path = src/f'{x["trace"]}-{x["light"]}-{x["phase"]}-{act}.json'
            if live:
                while not path.exists() or time.time()-path.stat().st_mtime<1:
                    require(time.monotonic()-start<1800,"Pilot did not finish")
                    time.sleep(2)
            row = read(path)
            require(row["anchor"]==x and row["action"]==act,"Anchor")
            jobs[x["trace"],x["light"],x["phase"],act] = row
            h,o = score(src,cases[x["trace"]],row,bank)
            histories.extend(h)
            outputs.extend(o)
        if len(jobs)%20==0:
            print("Checked",len(jobs),len(histories),flush=True)
    if live:
        while not (src/"complete.json").exists():
            require(time.monotonic()-start<1800,"Pilot incomplete")
            time.sleep(2)
    done = read(src/"complete.json")
    require(all(digest(src/(k+".json"))==done[k] for k in ("design","results")),"Pilot integrity")
    results = read(src/"results.json")
    require(len(jobs)==len(results)==160 and len(outputs)==5600 and
            all(jobs[z["anchor"]["trace"],z["anchor"]["light"],z["anchor"]["phase"],z["action"]]==z for z in results),"Final panel")
    export(dest/"histories.csv",histories)
    export(dest/"branches.csv",outputs)
    save(dest/"audit.json",dict(seconds_including_wait=time.monotonic()-start,source=done,
        code=digest(Path(__file__)),core=digest(Path(__file__).with_name("core.py")),
        branches=digest(dest/"branches.csv"),histories=digest(dest/"histories.csv")))


if __name__=="__main__":
    main(Path(sys.argv[1]),"--live" in sys.argv)
