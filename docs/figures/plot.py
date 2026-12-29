"""Rebuild README charts from audited Phase 50 runs with Matplotlib."""
import csv
from pathlib import Path
from statistics import mean

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

HERE = Path(__file__).resolve().parent
DATA = HERE.parents[1] / "results" / "phase50" / "runs.csv"
INK, BLUE, SKY, RUST = "#192f40", "#17516b", "#99d4ce", "#ad4925"
plt.rcParams.update({"text.color": INK, "axes.labelcolor": INK,
                     "xtick.color": INK, "ytick.color": INK, "font.size": 12})


def canvas(title, height):
    fig, ax = plt.subplots(figsize=(11, height))
    fig.subplots_adjust(left=.215, right=.90, top=1-.98/height, bottom=.48/height)
    fig.text(.024, 1-.36/height, title, size=17, weight="bold")
    ax.spines[:].set_visible(False)
    ax.tick_params(length=0, pad=9)
    ax.set_axisbelow(True)
    ax.grid(axis="x", color="#dce4e8")
    return fig, ax


def directional(rows):
    names = {"pressure": "Max Pressure", "graded": "Matched pressure",
             "actuated": "Actuated", "B": "Agent B", "fixed30": "Fixed 30 s",
             "scripted": "Fixed 42 s", "hybrid": "Hybrid", "new": "Approach encoder"}
    excluded = {r["trace"] for r in rows if int(r["failed"])}
    panel = [r for r in rows if r["regime"] == "directional" and r["trace"] not in excluded]
    assert len(panel) == 7 * 20
    fig, ax = canvas("Directional traffic   /   Mean delay per vehicle (s)", 5)
    fig.legend(handles=[Patch(color=BLUE, label="Waiting to enter"),
                        Patch(color=SKY, label="Time loss after entry")],
               loc="upper left", bbox_to_anchor=(.013, .91), ncol=2, frameon=False)
    for i, arm in enumerate(names):
        sample = [r for r in panel if r["arm"] == arm]
        entry = mean(float(r["entry"]) for r in sample)
        delay = mean(float(r["delay"]) for r in sample)
        ax.barh(i, entry, height=.67, color=BLUE)
        ax.barh(i, delay-entry, left=entry, height=.67, color=SKY)
        ax.text(entry/2, i, f"{entry:.1f}", color="white", ha="center", va="center")
        ax.text((entry+delay)/2, i, f"{delay-entry:.1f}", ha="center", va="center")
        ax.text(delay+11, i, f"{delay:.1f}", weight="bold", va="center")
    ax.set_yticks(range(8), names.values())
    ax.set(ylim=(7.6, -.6), xlim=(0, 770), xticks=range(0, 701, 100))
    fig.savefig(HERE / "directional.png", dpi=180)


def surge(rows):
    panel = [r for r in rows if r["regime"] == "surge"]
    traces = sorted({r["trace"] for r in panel})
    fig, ax = canvas("Surge traffic   /   Agent B minus Max Pressure (s per vehicle)", 4.9)
    for i, trace in enumerate(traces):
        group = [r for r in panel if r["trace"] == trace]
        ref, = [float(r["delay"]) for r in group if r["arm"] == "pressure"]
        diffs = [float(r["delay"])-ref for r in group if r["arm"] == "B"]
        assert len(diffs) == 5
        ax.hlines(i, min(diffs), max(diffs), color="#b4c1c7", lw=1.6)
        ax.scatter(diffs, [i]*5, s=60, edgecolors=INK, facecolors="white", zorder=3)
        m = mean(diffs)
        color = BLUE if m < 0 else RUST
        ax.scatter(m, i, marker="D", s=85, color=color, zorder=4)
        ax.text(149, i, f"{m:+.1f}", va="center", weight="bold", color=color)
    ax.axvline(0, color=INK, lw=1)
    ax.set(ylim=(7.6, -.6), xlim=(-330, 140), xticks=[-300,-200,-100,0,100])
    ax.set_yticks(range(8), ["Trace " + t for t in traces])
    for x, label, c in [(-310,"Lower delay with B",BLUE),(8,"Lower with pressure",RUST)]:
        ax.text(x, -.95, label, color=c, weight="bold", size=11)
    fig.savefig(HERE / "surge.png", dpi=180)


if __name__ == "__main__":
    with DATA.open(encoding="utf-8", newline="") as stream:
        runs = list(csv.DictReader(stream))
    assert len(runs) == 480
    directional(runs)
    surge(runs)
