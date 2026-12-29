"""Online-compatible rules. The only history is past sensor and signal data."""
from itertools import combinations
import xml.etree.ElementTree as ET
from research.reporting.phase5 import require

RULES = ("stays","conflict","persistent","across_green","strict","phase27")


def geometry(net,j):
    root = ET.parse(net)
    junction = root.find(f"junction[@id='{j}']")
    lanes = {k:i for i,k in enumerate(junction.get("intLanes").split())}
    for x in root.findall(f"connection[@tl='{j}']"):
        lanes[x.get("via")] = int(x.get("linkIndex"))
    foes = {(int(x.get("index")),i) for x in junction.findall("request")
            for i,v in enumerate(reversed(x.get("foes"))) if v=="1"}
    require(len(lanes)==16 and foes and all((b,a) in foes for a,b in foes),"Topology")
    return lanes,foes


def features(dwell,lanes,foes):
    pairs = [(min(a,b),max(a,b)) for ((ka,a),(kb,b)) in combinations(dwell.items(),2)
             if (lanes[ka.split("=")[0]],lanes[kb.split("=")[0]]) in foes]
    return (max((x for x,y in pairs),default=0),
            max((x for x,y in pairs if y>=30),default=0))


def flags(q,down,phase,age,gap,one,two,overlap,long_pair):
    stays = gap>=10 and one>=30 and two>=10
    persistent = gap>=10 and long_pair>=10
    return dict(stays=stays,conflict=overlap>=10,persistent=persistent,
        across_green=persistent and phase in (0,2) and min(gap,long_pair)>=age+4,
        strict=gap>=20 and long_pair>=20,
        phase27=phase==2 and age==30 and q>=80 and down>=18 and stays)

