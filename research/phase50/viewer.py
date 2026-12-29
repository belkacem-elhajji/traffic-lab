"""Build a self-contained two-controller viewer from SUMO floating car data."""
from pathlib import Path
import tempfile,sys,base64,gzip,json,struct
import xml.etree.ElementTree as ET
from research.phase50.demo import ROOT,NAMES,read,p,require


def frames(file):
    buf = bytearray()
    for _,step in ET.iterparse(file):
        if step.tag!="timestep":
            continue
        if float(step.get("time"))>=1500:
            break
        buf.extend(struct.pack("<H",len(step)))
        for v in step:
            x = round((float(v.get("x"))+100)*4)
            y = round((200-float(v.get("y")))*4)
            angle = round(float(v.get("angle"))*256/360)%256
            require(0<=x<4096 and 0<=y<2048,"Geometry")
            buf.extend(struct.pack("<I",x+(y<<12)+(angle<<23)+(int(float(v.get("speed"))<.1)<<31)))
        step.clear()
    return base64.b64encode(gzip.compress(buf,compresslevel=5,mtime=0)).decode()


def main(src,demo):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="viewer50-"))
    print(dest,flush=True)
    records = read(demo/"replay.json")
    data = {}
    for r in records:
        regime,k = r["name"].split("-")
        if k not in ("B11","pressure","hybrid11"):
            continue
        path = src/read(src/f'{k}-{r["trace"]}.json')["folder"]
        sig = p.load(path/"signals.csv")
        q = p.load(path/"queues.csv")
        data.setdefault(regime,{})[k] = dict(name=NAMES[k],trace=r["trace"],
            frames=frames(demo/(r["name"]+".fcd.xml")),
            lights="".join(x["actual"] for x in sig[:3000]),
            queues=[sum(int(v) for l,v in x.items() if l!="end_s") for x in q[:1500]])
    require(len(data)==3 and all(len(v)==3 for v in data.values()),"Coverage")
    html = Path(__file__).with_name("viewer.html").read_text(encoding="utf-8-sig")
    (dest/"TrafficLab.html").write_text(html.replace("__DATA__",json.dumps(data)),encoding="utf-8")


if __name__=="__main__":
    main(*map(Path,sys.argv[1:]))
