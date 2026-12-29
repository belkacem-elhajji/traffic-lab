"""Generate a local comparison matrix from audited results."""
from pathlib import Path
import tempfile
import sys
from research.phase36.audit import ROOT,load,require,DURATIONS


def matrix(rows):
    parts = ['<table><thead><tr><th>Trace</th><th>Signal</th>']
    parts.extend(f"<th>+{d} s</th>" for d in DURATIONS)
    parts.append("</tr></thead><tbody>")
    for i in range(0,len(rows),6):
        group = rows[i:i+6]
        r = group[0]
        require(tuple(int(x["duration"]) for x in group)==DURATIONS and
                all(x["trace"]==r["trace"] for x in group),"Grid")
        if i in (0,30):
            title = "Five focal cases" if not i else "Additional controls"
            parts.append(f'<tr><td class="header" colspan="8">{title}</td></tr>')
        best = min((float(x["mean_delay_s"]) for x in group if x["mean_delay_s"]),default=None)
        parts.append(f'<tr><th>{r["trace"]}</th><td>{r["light"]} · {r["t"]} s</td>')
        for x in group:
            if x["mean_delay_s"]:
                delay = float(x["mean_delay_s"])
                css = "best" if delay==best else ""
                content = f"{delay:,.1f}"
            else:
                css,content = "bad",x["unfinished"]+" left"
            parts.append(f'<td class="{css}">{content}</td>')
        parts.append("</tr>")
    return "".join(parts)+"</tbody></table>"


def main(src):
    dest = Path(tempfile.mkdtemp(dir=ROOT/"runs",prefix="matrix36-"))
    rows = load(src/"runs.csv")
    require(len(rows)==96,"Panel")
    page = """<!doctype html><html lang="en"><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Green extension comparison</title>
<style>body{font:16px/1.5 system-ui;color:#172e42;background:#f6f9fc;margin:3% auto;padding:15px;max-width:1070px}
header{color:#126861;letter-spacing:2px;font-weight:bold}p{max-width:810px}div{overflow:auto}
table{width:100%;border-collapse:collapse;white-space:nowrap;font-size:15px;font-variant-numeric:tabular-nums;background:white}
td,th{text-align:right;padding:8px 13px;border-bottom:1px solid #d5dfe6}thead{background:#173449;color:white}
.best{background:#cdf1e1;color:#075744;font-weight:bold}.bad{background:#ffe5d9;color:#9e3718;font-weight:bold}
.header{text-align:left;color:#1b455d;background:#e6eef7;font-weight:bold}tbody tr:hover{outline:2px solid #8da6c0;outline-offset:-2px}</style>
<header>TRAFFIC RL &nbsp; / &nbsp; PHASE 36</header>
<h1>How long should green last?</h1>
<p>Mean trip delay in seconds per scheduled vehicle. Each row starts from one identical state at the indicated signal and time. Zero switches immediately after the 30-second minimum.</p>
<p><span class="best">Green</span> marks the lowest observed delay among completed trials in each row.
<span class="bad">Orange</span> shows vehicles still unfinished at 6000 seconds. A row winner is known only after simulation.</p><div>"""
    (dest/"comparison.html").write_text(page+matrix(rows)+"</div></html>",encoding="utf-8")
    print(dest)


if __name__=="__main__":
    main(Path(sys.argv[1]))
