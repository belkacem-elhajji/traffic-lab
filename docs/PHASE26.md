# Phase 26 — Can J1 distinguish gridlock from ordinary congestion?

**The frozen agents showed no reliable early warning.** The last legal decision before the blockage was actionable. Extra measurements distinguished this single event only with thresholds chosen in hindsight. Treat these as hypotheses for new traffic.

## Evidence

We replayed all 40 Phase 24 J1 surge branches, two first actions and two continuations on each of ten training traces. Each replay matched original signals, queues and trip records. One reference HOLD run on trace 1408 failed. The other 39 cleared, including three sharing its demand. No model fitting, final traffic or original project changes. All 116 legacy checks and 139 tests passed.

The first second when all three final vehicles were continuously present in their final J1 internal lanes through cutoff was **1616**. This retrospective marker uses identities only for scoring. It may precede complete standstill. A warning at t uses only completed steps through t, before the next action. Sensors count consecutive samples of the same vehicle on the same internal lane, including any movement within it. Discharge means new vehicle IDs on the four exit lanes, never occupancy. Legal warnings require both actions to be available and the condition still active. We count each recovery with any alert once. Repeated branches share demand and are not independent trials.

| Decision | Lead | Reference SWITCH minus HOLD value | Nearest recovery | Matched recovery value |
|---|---:|---:|---|---:|
| 1578 | 38 s | +0.05786 | 1417 at 1459 | +0.05878 |
| 1611 | 5 s | +0.00824 | 1423 at 1229 | +0.00647 |

Both frozen J1 models favored SWITCH at both decisions and on their nearest controls. The alternative margins were +16.15 and +17.72 in its own units. Q differences express action preferences, not gridlock probabilities. Neighbors minimize Euclidean distance on the 15 normalized inputs at the same phase and age on other traces. We checked 15748 recorded decision states and verified queue, downstream and signal alignment. The current network has no internal lane history or exit-flow history. This does not establish that every classifier using existing inputs must fail.

## Alert trade-offs

| Rule | First continuous alert | First legal alert | Recoveries flagged at legal decisions |
|---|---:|---:|---:|
| At least 80 halted on approaches | 576 | 576 | 39/39 |
| At least 25 halted on E1 | 1148 | 1149 | 35/39 |
| Both queue thresholds | never | never | 13/39 |
| At least 40 halted, 15 s green and 15 s without exit | 1002 | 1446 | 38/39 |
| Two internal vehicles present at least 10 s each | 996 | 1281 | 26/39 |
| Three internal vehicles present at least 10 s each | 1327 | 1644 | 7/39 |
| At least 40 halted, 30 s without exit and three internal stays of 30 s | 1645 | 1677 | 0/39 |

The last rule identifies an existing jam 61 s late at a legal decision. Continuous monitoring also flagged a four-second transient on trace 1411. Early threshold crossings can be unrelated congestion, so long lead times alone are misleading.

## Was there still time to act?

At 1611 we extended the 30-second phase-2 green by one or 30 seconds. We verified identical prehistories, held J2 timing fixed and shifted the remaining recorded J1 schedule. One extra second reproduced 868 unfinished at 6000. Thirty extra seconds cleared 1432 vehicles by 3956 with mean delay 1205.37 seconds per scheduled vehicle. Both had zero collisions and teleports. As at 1578 in Phase 25, a timing change can avert this failure. This does not test a learned response or establish a universally beneficial extension.

## Exploratory overlap

At the same phase and age, 35 recovery runs met or exceeded both queue readings at 1578. Adding the exit gap and two longest internal stays still left seven recoveries on five traces. At 1611, 18 recoveries met both queue readings. The combination of 80 halted, 18 downstream, 10 seconds without exit and internal stays of 30 and 10 seconds had zero matches among recoveries. These are the observed failure values, selected after the fact. Across all decision clocks, relaxing downstream to 15 produced three false runs. Raising it to 20 missed the failure. Increasing the exit gap to 15 with downstream 15 delayed the alert to 1644.

**Next study** — Freeze the five thresholds and phase/age condition before collecting independent training-split surge traces. Log warnings passively. Report recovered traces flagged, duration, lead at legal decisions and missed failures. Group by demand and retain all timeouts. If there are no new failures, report false alarms only. Require independent failures before claiming predictive performance or changing training.

## Reproduction

Base cb42486, Python 3.12.16, CPU torch 2.9.1, SUMO 1.22.0. Four workers took 71.5 s for collection. Use fresh printed paths on repeat. The evidence archive includes branch-level alarms, timeline, summary, comparisons, decisions and probe outcomes.

    .\.venv\Scripts\python.exe -m research.phase26.collect
    .\.venv\Scripts\python.exe -m research.phase26.audit runs/phase26-p8dcaet9
    .\.venv\Scripts\python.exe -m research.phase26.probe
    .\.venv\Scripts\python.exe -m research.phase26.overlap runs/audit26-lyz6hhos
