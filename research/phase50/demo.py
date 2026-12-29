"""Build stand-alone SUMO GUI replays from realized phase timings and verify vehicle outcomes."""
from pathlib import Path
import tempfile,sys,subprocess
from itertools import groupby
import xml.etree.ElementTree as ET
from research.phase50.final import ROOT,read,save,require,p,digest
from research.baseline import NET
from research.signals import STATES
from research.evaluate import setup

NAMES = {"B11":"Agent B","new11":"Phase 48","hybrid11":"Hybrid","fixed30":"Fixed 30",
         "scripted":"Fixed 42","actuated":"Actuated","pressure":"Max Pressure","graded":"Matched pressure"}


def build(src,dest,k,t,binary,record=False):
    row = read(src/f"{k}-{t}.json")
    path = src/row["folder"]
    m = read(path/"manifest.json")
    sig = p.load(path/"signals.csv")
    net = ET.parse(path/NET)
    for z,j in enumerate(("J1","J2")):
        logic = net.find(f"./tlLogic[@id='{j}']")
        for old in list(logic):
            logic.remove(old)
        for state,group in groupby(sig[z::2],lambda x:x["state"]):
            ET.SubElement(logic,"phase",state=state,duration=str(len(list(group))))
        # SUMO checks the loop even though the replay ends before it wraps.
        for i in range(STATES.index(state)+1,4):
            ET.SubElement(logic,"phase",state=STATES[i],duration="3" if i%2 else "30")
    name = f'{row["regime"]}-{k}'
    net.write(dest/(name+".net.xml"),encoding="utf-8")
    route = row["route"]
    if not (dest/route).exists():
        (dest/route).write_bytes((path/route).read_bytes())
    require(digest(dest/route)==row["sha"],"Demand")
    cfg = ET.Element("configuration")
    for section,options in [("input",{"net-file":name+".net.xml","route-files":route}),
                            ("time",{"end":m["end_s"]}),("processing",{"time-to-teleport":-1}),
                            ("random_number",{"seed":t+10000})]:
        parent = ET.SubElement(cfg,section)
        for key,value in options.items():
            ET.SubElement(parent,key,value=str(value))
    config = name+".sumocfg"
    ET.ElementTree(cfg).write(dest/config,encoding="utf-8")
    output = dest.parent/(name+".xml")
    args = [str(binary),"-c",config,"--tripinfo-output",str(output),"--tripinfo-output.write-unfinished","--no-step-log"]
    if record:
        args += ["--fcd-output",str(dest.parent/(name+".fcd.xml"))]
    result = subprocess.run(args,cwd=dest,capture_output=True,text=True,timeout=90)
    require(result.returncode==0 and "Missing yellow" not in result.stderr,result.stderr[-500:])
    def trips(file):
        return {v.get("id"):tuple(v.get(field) for field in ("depart","arrival","timeLoss","departDelay","waitingTime"))
                for v in ET.parse(file).findall("tripinfo")}
    a,b = trips(path/"trips.xml"),trips(output)
    require(a==b,f"{name} mismatch {sum(a[i]!=b.get(i) for i in a)}")
    return dict(name=name,trace=t,config=config,trips=len(a),unfinished=m["unfinished"])


def main(src):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="demo50-"))
    print(dest,flush=True)
    gui = dest/"SUMO"
    gui.mkdir()
    binary = setup()
    records = []
    for t in (3000,3001,3002):
        for k in NAMES:
            records.append(build(src,gui,k,t,binary,k in ("B11","pressure","hybrid11")))
            print(records[-1]["name"],flush=True)
    save(dest/"replay.json",records)


if __name__=="__main__":
    main(Path(sys.argv[1]))
