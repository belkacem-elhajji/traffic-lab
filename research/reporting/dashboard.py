"""Self-contained HTML companion to a verified Phase 5 export."""
import csv
import json
from pathlib import Path
import sys


def render(folder):
    data = {}
    for kind in ("episodes", "effects", "agents"):
        with (folder/(kind+".csv")).open(newline="") as fp:
            data[kind] = [{k: v for k, v in row.items() if k not in
                           {"route_sha256", "J1_after", "J2_after", "initial", "final"}}
                          for row in csv.DictReader(fp)]
    template = Path(__file__).with_name("dashboard.html").read_text(encoding="utf-8-sig")
    with (folder/"pilot.html").open("x", encoding="utf-8") as fp:
        fp.write(template.replace("__DATA__", json.dumps(data).replace("<", "\\u003c")))


if __name__ == "__main__":
    render(Path(sys.argv[1]))
