# Phase 36 — How long should green be extended?

**No fixed extension prevented gridlock without a delay cost.** Extensions of 5, 10, 15 and 20 seconds cleared every selected state. All four increased mean delay on the 14 traces that already cleared with immediate switching. Do not select one universal duration from this panel.

| Extension | Cleared | Unfinished vehicles | Mean delay change on 12 common completions, s/vehicle | Higher delay on common cases | Change in outstanding time on all 16, s/vehicle |
|---|---:|---:|---:|---:|---:|
| 0 s | 14/16 | 466 | 0 | — | 0 |
| 5 s | 16/16 | 0 | +25.82 | 10/12 | −33.76 |
| 10 s | 16/16 | 0 | +34.57 | 8/12 | −35.12 |
| 15 s | 16/16 | 0 | +36.05 | 6/12 | −34.63 |
| 20 s | 16/16 | 0 | +33.43 | 6/12 | −29.91 |
| 30 s | 14/16 | 1765 | +6.21 | 6/12 | +204.78 |

## Where the trade-off came from

- Immediate switching gridlocked J2 on 1833 and 1840. Five seconds was the shortest tested extension that rescued both. All longer extensions also rescued them.
- Thirty seconds introduced J2 gridlock on 1834 and 1948 with 758 and 1007 vehicles unfinished. These two failures are excluded from its complete-only delay. On 1948 immediate switching was best. Even five seconds added about 155 seconds per vehicle. Fifteen added about 15 seconds.
- On 1943 switching immediately also minimized delay. On 1834 ten seconds performed best. This variation is important when considering a learned duration.
- For the 14 traces that cleared at zero, mean delay changed by +31.25, +30.94, +30.23 and +37.98 seconds for 5, 10, 15 and 20 seconds. Their paired 95% intervals were [8.07, 60.40], [1.87, 66.21], [−0.94, 68.62] and [−4.35, 88.85]. The smallest point estimate is not a reliable winner.
- On the 11 additional controls alone, all durations cleared, but average delay increased for every extension. Ten seconds yielded the lowest observed time outstanding on all 16, yet its paired difference versus zero was −35.12 seconds [−164.40, 47.45]. The apparent benefit depends heavily on the selected rescues.

## Protocol

We selected 16 prior training-split surge states. The five focal decisions were 1833 at J1 second 2141, 1834 and 1840 at J2 second 789, 1948 at J2 second 789 and 1943 at J1 second 2200. The comparison panel used the other five Phase 34 late interventions plus the first three earlier shared interventions per junction in trace order. These are development cases selected in part for known outcomes. They cannot estimate population gridlock risk.

We replayed each trace separately six times from the beginning with its saved demand, SUMO seed, network and frozen Phase 15 A seed 11 at update 750. The same setup and scheduled prelude were used up to each decision. We compared normalized SUMO snapshot hashes at the decision, the 15 inputs, and pre-action queue and signal histories. Each original decision was SWITCH at age 30. An extension forces HOLD for the specified whole seconds and then SWITCH, automatically at the 60-second cap. Three seconds of yellow follow. The other junction and subsequent decisions follow the same underlying logic, so later traffic responses and signal offsets can differ.

## Scoring and evidence

All unfinished branches count as failures. Gridlock requires no network arrival or local exit for the last 300 seconds, at least two persistent internal occupants at that light and unfinished traffic at 6000 seconds. A blank trip delay means incomplete service. Time outstanding measures scheduled departure to arrival, counting unfinished vehicles through 6000. Entry wait includes vehicles still pending. Both measures cover all branches and are lower bounds on unfinished journeys. Complete delay is SUMO timeLoss plus departure delay per scheduled vehicle.

The summary reports extension minus immediate switch. Positive delay differences are worse. Pairwise delay excludes a trace if either branch failed. The common subset keeps only traces cleared by every duration for a consistent comparison. It excludes the hardest failures, so interpret it alongside the full clearance counts. The 95% percentile intervals use 10000 paired resamples of traces and describe this small panel only. Multiple durations were explored. Observed row winners use future outcomes and are not an online decision strategy.

The matrix reports mean delay or unfinished counts. runs.csv includes per-trace outcomes, pending vehicles, entry wait, stopped time, p95 delay, worst origin delay and snapshot keys. summary.csv includes paired effects and uncertainty for all traces, additional controls and common completions.

## Recommendation

Keep immediate switching available. Before training, test 0, 5, 10 and 15 seconds on independent demand with the decision point chosen online, and include runs without an intervention. Measure pending delay and worst-origin service as well as clearance. The 5-second action warrants testing as the smallest successful rescue here. It is not a safe default.

## Reproduction

Base 81f0c85, Python 3.12.16, CPU torch 2.9.1, SUMO 1.22.0. Collection took 190.2 seconds with five workers including parity. All 96 branches matched their group's starting state. All 26 available historical endpoints reproduced identical signals, queues and trips. No teleports or collisions occurred. All 174 tests and 116 legacy hash checks passed. Use fresh printed directories on repeat.

    .\.venv\Scripts\python.exe -m research.phase36.collect
    .\.venv\Scripts\python.exe -m research.phase36.audit runs/phase36-k9i14l20
    .\.venv\Scripts\python.exe -m research.phase36.matrix runs/audit36-3c356zgu
