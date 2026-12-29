"""Standalone trace-level comparison including cutoff failures."""
from pathlib import Path
import tempfile
import sys
from research.phase34.audit import ROOT,load,export,require,TRACES


def delta(a,b,key):
    return float(b[key])-float(a[key]) if a[key] and b[key] else None


def compare(rows):
    for t,a,b in zip(TRACES,rows[::2],rows[1::2],strict=True):
        require(t==int(a["trace"])==int(b["trace"]) and
                (a["window"],b["window"])==("cutoff","full"),"Trace order")
        yield dict(trace=t,regime=a["regime"],timing="late" if b["late"]=="True" else
            ("shared" if b["t"] else "none"),light=b["light"],second=b["t"],
            original_unfinished=int(a["unfinished"]),full_unfinished=int(b["unfinished"]),
            delay=delta(a,b,"mean_delay_s"),p95=delta(a,b,"p95_delay_s"),
            worst=delta(a,b,"worst_origin_mean_s"),burden=delta(a,b,"burden"),
            end=delta(a,b,"end_s"))


def table(rows):
    parts = ['<table><thead><tr><th>Trace</th><th>Demand</th><th>Action</th><th>Unfinished<br>cutoff → full</th>'
             '<th>Mean delay Δ</th><th>P95 delay Δ</th><th>Worst origin Δ</th><th>End time Δ</th></tr></thead><tbody>']
    for r in rows:
        act = (r["light"]+" · "+r["second"]+" s") if r["second"] else "—"
        parts.append(f'<tr><td>{r["trace"]}</td><td>{r["regime"]}</td><td>{act}</td>'
                     f'<td>{r["original_unfinished"]} → {r["full_unfinished"]}</td>')
        for k in ("delay","p95","worst","end"):
            v = r[k]
            if v is None:
                parts.append('<td>—</td>')
            else:
                cls = 'bad' if v>0 else 'good' if v<0 else ''
                parts.append(f'<td class="{cls}">{v:+.2f}</td>')
        parts.append('</tr>')
    return '<div>'+"".join(parts)+'</tbody></table></div>'


def main(src):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="detail34-"))
    print(dest)
    rows = list(compare(load(src/"runs.csv")))
    export(dest/"changes.csv",rows)
    late = [r for r in rows if r["timing"]=="late"]
    fixed = [r for r in rows if r["timing"]!="late"]
    title = f"Removing the cutoff changed {len(late)} of {len(rows)} scenarios"
    page = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Phase 34 · Late intervention</title>
<style>body{font:16px/1.5 system-ui;color:#153349;background:#f6f9fc;margin:3% auto;padding:16px;max-width:1060px}
header{font-weight:bold;letter-spacing:2px;color:#106457}h1{line-height:1.2}p{max-width:820px}div{overflow:auto}
table{width:100%;border-collapse:collapse;white-space:nowrap;font-size:14px;font-variant-numeric:tabular-nums;background:white}
td,th{text-align:right;padding:10px;border-bottom:1px solid #d5dfe6}th{background:#173449;color:white}
.good{color:#006452;background:#e4f6ee}.bad{color:#9e3718;background:#ffede6}summary{cursor:pointer;font-weight:bold;margin:24px 0}
</style><header>TRAFFIC RL &nbsp; / &nbsp; PHASE 34</header>"""
    page += f"<h1>{title}</h1>"
    page += """<p>Each row compares the same demand with eligibility through 2100 seconds and through the full run.
The action column shows when the full-run controller added 30 seconds of green. Differences are full minus cutoff in seconds.
Green indicates a reduction, orange an increase. Missing delays indicate incomplete service.</p>"""
    page += "<h2>Late interventions</h2>"+table(late)
    failures = [r for r in rows if r["original_unfinished"] or r["full_unfinished"]]
    if failures:
        page += "<h2>Any incomplete run</h2>"+table(failures)
    page += f"<details><summary>Show {len(fixed)} unchanged pairs</summary>"+table(fixed)+"</details></html>"
    (dest/"comparison.html").write_text(page,encoding="utf-8")


if __name__=="__main__":
    main(Path(sys.argv[1]))
