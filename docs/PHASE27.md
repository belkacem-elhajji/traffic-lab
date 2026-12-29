# Phase 27 — Prospective surge warning study

**The frozen J1 warning failed to give a useful advance alert in this panel.** Both warnings cleared naturally. The sole network gridlock occurred at J2. With zero J1 events, J1 sensitivity and lead time are unmeasurable.

## Frozen protocol

Before generating routes we recorded the gate, labels and provisional 5% false-alarm benchmark in protocol.json. We generated 60 distinct training surge traces 1600–1659, simulator seed trace + 10000. Each used the Phase 24 J1 prelude with alternating search starts of 650 and 400 s, a forced HOLD and frozen Phase 15 A seed 11 update 750 at both lights. All 60 reached that intervention. The validation mode flag disables learning. Demand belongs to the training split. No action depended on the warning.

At J1 phase 2 age 30 require at least 80 halted on approaches, 18 halted on E1, 10 seconds without exit and two internal vehicle stays of at least 30 and 10 consecutive seconds on their respective lanes. Measurements stop at the decision boundary. The audit reconstructed dwell and exit gaps and matched all online alerts across 3140 eligible decisions. The endpoint requires unfinished vehicles, no arrival or J1 discharge over the final 300 seconds and two or more persistent internal occupants. Onset is the first continuous presence of the final persistent lane/vehicle set, defined retrospectively. Timely means 1–60 seconds before onset. Count any alert in a completed trace once.

## Outcomes

| Screening condition at the same clock | Recoveries flagged out of 59 |
|---|---:|
| Approach and exit queues only | 46 |
| Exit gap and internal stays only | 11 |
| All conditions | 2 |

The observed 3.39% false-alarm rate has a 95% Wilson interval of 0.93–11.54% across recovered demand traces. The upper bound exceeds the provisional 5% benchmark. These are conditional results for one controller and setup. They do not measure other policies or establish a safe operating threshold.

| Trace | Warning at s | Next exit at s | Exits in next 60 s | Cleared at s |
|---|---:|---:|---:|---:|
| 1626 | 1028 | 1029 | 14 | 3887 |
| 1647 | 1200 | 1204 | 12 | 3583 |

The two transient stalls looked serious. At the alerts, respectively 98 and 87 vehicles were halted, while the two longest internal stays were 49/30 and 33/21 seconds. No collisions or teleports occurred across the panel. Service, stopped time, delay tails, approach fairness and completion appear in runs.csv. Delay is unavailable on the failed run.

## Secondary localization of trace 1621

The original J1 protocol kept this as other_timeout. Of 1442 scheduled vehicles, 416 arrived, 193 remained on the network and 833 were pending at 6000 s. The last arrival was at 1360. No warning fired. A separate replay with J2 sensing matched signals, queues and trip records. The same persistence definition at J2 gave onset 1224 s. Five vehicles occupied internal lanes at cutoff. There were 4809 final seconds without a J2 exit.

A post hoc mirror at J2 also gave no alert. At 1185, 39 seconds before onset, dwell and gap conditions held but the queues were 71 and 17, below 80 and 18. At 1218 the phase was 0 and downstream queue only 8 despite a 27-second exit gap. This illustrates how fixed queue and phase requirements can suppress warnings. Only the timeout received J2 instrumentation, so there is no J2 false-alarm estimate. The primary J1 classification remains unchanged.

## Next experiment

Evaluate both junctions continuously, then separately measure whether a warning is actionable at a legal decision. Compare persistence of conflicting internal movements and discharge across green periods against temporary stalls. Use traces 1408, 1621, 1626 and 1647 for development only. Freeze a new rule before testing untouched training traces. Retain timeouts and do not infer general sensitivity from one event. Keep training paused.

## Reproduction

Base 7c0fd21, Python 3.12.16, CPU torch 2.9.1, SUMO 1.22.0. Panel collection took 106.1 s with five workers. Simulator parity, 116 legacy hashes and 144 tests passed. No final demand access. Substitute fresh run directories when repeating.

    .\.venv\Scripts\python.exe -m research.phase27.collect
    .\.venv\Scripts\python.exe -m research.phase27.audit runs/phase27-27stxiwr
    .\.venv\Scripts\python.exe -m research.phase27.mirror runs/phase27-27stxiwr
