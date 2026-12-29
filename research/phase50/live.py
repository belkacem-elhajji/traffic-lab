"""Run a controller live through TraCI on independent demonstration demand."""
import argparse
import shutil
import tempfile
import xml.etree.ElementTree as ET
from pathlib import Path
from research.phase50.final import ROOT,BASE,ARMS,REGIMES,SEEDS,LIMIT,model,a,deep,p,save,digest
from research.baseline import INPUT,NET,ADD,HORIZON
from research.demand import generate
from research.evaluate import setup,simulate,score


def main(args):
    p.configure()
    k = args.controller
    s = args.seed if k in ARMS else 0
    agent = model(k,s)
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="live50-"))
    print(dest,flush=True)
    trace = 170+REGIMES.index(args.traffic)
    route,sha = generate(dest,args.traffic,trace,"pilot")
    for f in (NET,ADD):
        shutil.copyfile(INPUT/f,dest/f)
    origins = {v.get("id"):v.find("route").get("edges").split()[0] for v in ET.parse(route).findall("vehicle")}
    name = k+str(s) if s else k
    adapter = a.old.Fixed() if k=="fixed30" else None
    if agent:
        cls = {"new":deep.a.Policy,"B":a.old.Policy}.get(k,a.Policy)
        adapter = cls(name,agent,route,0)
    binary = setup()
    import traci
    import traci.constants as tc
    flags = []
    if not args.headless:
        binary = binary.with_name("sumo-gui"+binary.suffix)
        flags = ["--start","--delay","60","--quit-on-end"]
    r = dict(policy=name,seed=10000+trace,scheduled=len(origins),status="started",
             config=dict(limit_s=LIMIT,horizon_s=HORIZON),inputs={route.name:sha,NET:digest(dest/NET),ADD:digest(dest/ADD)})
    save(dest/"manifest.json",r)
    cmd = [str(binary),"-n",str(dest/NET),"-a",str(dest/ADD),"-r",str(route),
           "--seed",str(r["seed"]),"--time-to-teleport","-1","--no-step-log",
           "--tripinfo-output",str(dest/"trips.xml"),"--tripinfo-output.write-unfinished",*flags]
    try:
        traci.start(cmd)
        try:
            simulate(traci.getConnection("default"),tc,dest,r,adapter)
        finally:
            traci.close()
        score([v.attrib for v in ET.parse(dest/"trips.xml").findall("tripinfo")],origins,r)
        r["status"] = "ok"
        print(r["arrived"],"arrivals,",r["mean_delay_s"],"seconds mean delay")
    except Exception as exc:
        r.update(status="stopped or failed",error=str(exc))
        raise
    finally:
        save(dest/"manifest.json",r)


if __name__=="__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--controller",choices=ARMS+BASE,default="B")
    parser.add_argument("--seed",type=int,choices=SEEDS,default=11)
    parser.add_argument("--traffic",choices=REGIMES,default="directional")
    parser.add_argument("--headless",action="store_true")
    main(parser.parse_args())
