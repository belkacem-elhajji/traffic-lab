"""Generate a standalone, offline trace comparison from audited results."""
from pathlib import Path
import tempfile
import sys
import json
from research.phase31.audit import ROOT,load,ARMS,TRACES,require

PAGE = """<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Phase 31 · Traffic RL</title>
<style>
*{box-sizing:border-box}body{margin:0 auto;padding:32px 20px;max-width:1070px;font:16px/1.5 system-ui;color:#162f43;background:#f8fafc}
h1{font-size:clamp(26px,4vw,36px);line-height:1.2;margin:8px 0 14px}p{max-width:850px;margin:10px 0 22px}
header{color:#24696c;letter-spacing:1.7px;font-size:13px;font-weight:bold}
section{overflow:auto;background:white;border:1px solid #dce5eb;border-radius:10px;max-height:58vh}
table{width:100%;border-collapse:collapse;white-space:nowrap;font-size:14px;font-variant-numeric:tabular-nums}
td,th{padding:9px 13px;border-bottom:1px solid #e6ecf1;text-align:right}
td:first-child,th:first-child{text-align:left}th{position:sticky;top:0;background:#173448;color:white}
tr:hover{background:#f3f8fd}select{font:inherit;background:white;color:#153e51;padding:6px;border-radius:5px;border:1px solid #aebfca}
nav{display:flex;flex-wrap:wrap;gap:14px;margin:20px 0 8px}small{color:#455f76}
.neg{color:#007361}.pos{color:#ad461c}.failed{background:#ffeadc;font-weight:bold}
</style>
<header>TRAFFIC RL &nbsp; / &nbsp; PHASE 31 &nbsp; / &nbsp; SUMO</header>
<h1>Three controllers on the same traffic</h1>
<p>Each row compares one demand trace. Both policies could add 30 seconds to one green. The original controller ran without an extension.</p>
<nav>
<label>Measure <select id="measure">
<option value="burden">Time outstanding (s)</option>
<option value="mean_delay_s">Mean delay (s)</option>
<option value="p95_delay_s">95th percentile delay (s)</option>
<option value="worst_origin_mean_s">Worst approach mean delay (s)</option>
<option value="completion_pct">Completion at 1500 s (%)</option>
<option value="unfinished">Unfinished at cutoff</option></select></label>
<label>Traces <select id="subset"><option>All</option><option>Both acted</option><option>Warning only</option><option>Traffic only</option><option>Neither acted</option><option>Any timeout</option></select></label>
<label>Sort <select id="order"><option>Trace</option><option>Largest gap</option></select></label>
</nav>
<p id="note"></p>
<section><table><thead><tr><th>Controller</th><th>Actions</th><th>Timeouts</th><th>Mean</th><th>Paired traces</th></tr></thead><tbody id="stats"></tbody></table></section>
<p><small>Means use traces with valid readings for all three controllers. Action and timeout counts include every selected trace. Filters are exploratory.</small></p>
<section><table><thead><tr><th>Trace</th><th>Original</th><th>Warning</th><th>Traffic</th><th>Warning − traffic</th><th>Warning action</th><th>Traffic action</th></tr></thead><tbody id="details"></tbody></table></section>
<p><small>Actions show the junction and simulation second. Orange shading marks an incomplete run. The difference column uses green for a better warning result. The simulated demand and controller seed are fixed within each row.</small></p>
<script>
const data=DATA, el=id=>document.getElementById(id);
function render(){
 const m=el("measure").value, filter=el("subset").selectedIndex;
 const val=x=>x[m]===""?null:Number(x[m]), fmt=x=>x===null?"—":x.toFixed(2);
 const rows=data.filter(([o,w,t])=>[true,+w.trigger&&+t.trigger,+w.trigger&&!+t.trigger,!+w.trigger&&+t.trigger,!+w.trigger&&!+t.trigger,+o.failed||+w.failed||+t.failed][filter]);
 const ok=rows.filter(row=>row.every(x=>val(x)!==null));
 el("note").textContent=rows.length+" selected traces. "+(m==="burden"?"Time outstanding runs from scheduled departure to arrival or the 6000-second cutoff, including pending vehicles.":m==="completion_pct"?"Higher completion is better. Differences are percentage points.":"Lower values are better. Missing trip delay is shown as a dash.");
 el("stats").innerHTML=["Original","Warning","Traffic"].map((arm,i)=>"<tr><td>"+arm+"</td><td>"+rows.filter(r=>+r[i].trigger).length+"</td><td>"+rows.filter(r=>+r[i].failed).length+"</td><td>"+fmt(ok.length?ok.reduce((s,r)=>s+val(r[i]),0)/ok.length:null)+"</td><td>"+ok.length+"</td></tr>").join("");
 const gap=([o,w,t])=>val(w)===null||val(t)===null?null:val(w)-val(t);
 if(el("order").selectedIndex)rows.sort((a,b)=>Math.abs(gap(b))-Math.abs(gap(a)));
 const when=r=>+r.trigger?r.light+" · "+r.t+" s":"—";
 el("details").innerHTML=rows.map(r=>{
 const d=gap(r),s=m==="completion_pct"?-d:d;
 return "<tr><td>"+r[0].trace+"</td>"+r.map(x=>"<td class='"+(+x.failed?"failed":"")+"'>"+fmt(val(x))+"</td>").join("")+"<td class='"+(s<0?"neg":s>0?"pos":"")+"'>"+fmt(d)+"</td><td>"+when(r[1])+"</td><td>"+when(r[2])+"</td></tr>";
 }).join("");
}
document.querySelectorAll("select").forEach(s=>s.onchange=render);render();
</script></html>"""


def main(src):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="viewer31-"))
    rows = load(src/"runs.csv")
    require([(int(r["trace"]),r["arm"]) for r in rows]==[(t,a) for t in TRACES for a in ARMS],"Panel")
    data = [rows[i:i+3] for i in range(0,len(rows),3)]
    (dest/"comparison.html").write_text(PAGE.replace("DATA",json.dumps(data)),encoding="utf-8")
    print(dest)


if __name__=="__main__":
    main(Path(sys.argv[1]))
