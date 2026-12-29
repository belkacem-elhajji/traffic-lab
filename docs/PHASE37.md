# Phase 37 — Online green extensions

**Keep immediate switching available.** Ten and fifteen seconds cleared all 80 fresh scenarios, but both increased average waiting for vehicles already queued outside on otherwise successful runs. One baseline gridlock is too little evidence to pick a universal duration.

| Extra green | Gridlocks | Unfinished / pending at end | Change in outstanding time, all 80 | Change in trip delay, 78 common completions | Change in remaining entry wait, 56 common triggers |
|---|---:|---:|---:|---:|---:|
| 0 s | 1 | 837 / 644 | reference | reference | reference |
| 5 s | 1 | 875 / 681 | −1.81 s | −1.56 s | +2.99 s |
| 10 s | 0 | 0 / 0 | −19.16 s | +4.42 s | +15.17 s |
| 15 s | 0 | 0 / 0 | −21.29 s | +4.59 s | +15.73 s |

## Two different gridlocks

- **1524** at J2, second 987, pressure advantage 51. Immediate switching led to persistent blockage at J1. Every extension rescued it. Five seconds gave the lowest complete mean delay, 1221.71 s.
- **1520** at J2, second 789, advantage 43. Only five seconds caused J2 gridlock. At the demand horizon it had completed one more trip than zero, yet by the end 875 vehicles were unfinished. Mean delay with 0, 10 and 15 seconds was 1329.60, 1237.82 and 1107.02 s respectively.

Both failures met the gridlock criterion. No other timeouts occurred. With only one rescue driving the advantage over zero, paired 95% intervals for outstanding time include zero for every extension, respectively [−71.67, 67.09], [−69.39, 10.12] and [−75.18, 11.63] seconds. These comparisons establish the effects of changing duration on the matched simulations. They cannot establish future prevention rates.

## Ordinary congestion and service

The trigger fired on 46/60 surges, 12/12 directional peaks and 0/8 light scenarios. All 22 untouched trajectories matched. Across the 78 common completions the delay intervals for 5, 10 and 15 seconds were [−8.66, 5.49], [−4.54, 13.88] and [−7.53, 17.23] seconds. Worst-origin mean delay increased by 2.11, 5.69 and 11.85 seconds respectively.

| Change in trip delay | 5 s | 10 s | 15 s |
|---|---:|---:|---:|
| 58 surges cleared by all | +2.01 s | +8.22 s | +10.62 s |
| 12 directional peaks | −19.86 s | −10.96 s | −21.47 s |
| 8 light cases | 0 | 0 | 0 |

All surge and directional delay intervals include zero. Light cases tell us only that this rule did not intervene there.

## Vehicles outside the network

Across all 80 scenarios, mean entry wait was 712.20, 712.54, 696.89 and 696.27 seconds for 0, 5, 10 and 15 seconds. The failure on 1524 heavily affects this average.

We separately followed 22804 vehicles already waiting at 58 decisions. Including gridlocks, remaining wait changed by −6.29, −24.93 and −26.27 seconds. All three intervals include zero. Among the 21942 waiting on the 56 common triggers, baseline remaining wait was 630.54 seconds. Changes were +2.99 [−5.72, 11.77], +15.17 [1.31, 28.72] and +15.73 [−3.02, 33.65] seconds. Both longer durations increased that wait on 34 of 56 traces.

Exploratory split by the old cutoff shows changes of −4.69, +4.98 and +10.39 seconds on 12 late common triggers versus +5.09, +17.95 and +17.19 on 44 earlier ones. All late intervals include zero. Timing alone does not explain the extra wait.

## Next experiment

Before training, inspect existing J2 traces for 1520 and 1524 alongside similar successful switches. Compare downstream space, blocked movements, competing queues and changes in discharge before and after the decision. Check whether pre-action information could separate useful 10-second extensions from costly ones. Reserve independent demand for any subsequent rule test. No policy change is justified yet.

All 178 tests, 116 legacy hashes and native/scripted SUMO parity passed. Five workers took 531.6 seconds for collection including parity. All 58 trigger states matched across arms. No collisions or teleports. See results/phase37 for run-level evidence, paired summaries, pending cohorts, timing, protocol and verification hashes. No training or final test access.

## How to read the comparison

We generated 80 unique training-split routes once and ran all four durations separately on each. Surge seeds were 1500–1559, directional peaks 1560–1571 and light demand 1572–1579. SUMO seeds equal demand seeds plus 10000. No earlier route with these seeds was found in the local runs before collection. This is a deliberately surge-heavy development panel. It cannot estimate real-world incidence.

Each run uses the Phase 31 setup. J2 follows the frozen model. J1 uses the same scripted lead-in, with a search starting at 650 or 400 seconds by trace parity and a forced hold at the anchor if reached. Until that anchor J1 switches at age 55. Afterward the policy is Phase 15 A, seed 11, update 750. The comparison isolates duration within this setup. It does not rank the underlying policy against other signal algorithms.

At both lights the controller examines natural switch requests at age 30 throughout the episode. It uses only the last available queues and current signal state. At the first current-phase pressure advantage of at least 34 (Phase 31 scoring, J1 first for simultaneous triggers), it switches immediately or holds for exactly 5, 10 or 15 additional seconds then switches. No repeat intervention. The three-second yellow, 30–60 second green limits, route, simulator settings and model weights stay fixed. No exploration, optimization or future outcomes enter the decision.

The audit reconstructs the first qualifying switch from the zero arm's logs, matches normalized SUMO state hashes, observations and signal and queue histories, checks the realized extension and yellow interval, and compares signals, queues and trip records on all non-triggers. The zero arm records eligibility even though its action stays unchanged.

## Measurements

- Demand ends at 1500 seconds. Any unfinished run at 6000 counts as a failure. Gridlock additionally requires no arrivals or local exits for the last 300 seconds with at least two persistent internal occupants at that junction. Other timeouts stay separate.
- Outstanding time runs from scheduled departure to arrival. Entry wait runs from scheduled departure to actual insertion. Both include all scheduled vehicles through 6000 seconds, so unfinished values are lower bounds. Pending means still outside the network. Vehicles already inside can also remain unfinished.
- The additional pending analysis matches IDs scheduled strictly before the trigger that have yet to enter at that decision. A departure stamped at the trigger belongs to the next simulation step. Remaining wait begins at the decision and ends at entry or 6000. Scenarios with nobody waiting contribute to the main comparison only.
- Complete trip delay is SUMO timeLoss plus departure delay. Common completions compare the same scenarios across all durations and can underrepresent failures. Worst-origin delay uses each run's highest origin mean. Queue percentiles refer to the demand period. The CSV also records stopped time, p95 delay and completion at 1500.
- Effects are paired differences from zero with equal scenario weights. Positive time changes mean slower service. Intervals use 10000 paired percentile bootstrap resamples (seed 2901). They describe this mix of demand and one model seed, with no adjustment for multiple comparisons. Rare-event uncertainty is especially large. A zero observed count does not establish safety.

## Reproduction

Base 376943a with Phase 37 sources, Python 3.12.16, CPU torch 2.9.1, SUMO 1.22.0. Use the printed run directory on repeat.

    .\.venv\Scripts\python.exe -m research.phase37.collect
    .\.venv\Scripts\python.exe -m research.phase37.audit runs/phase37-qvkiju0i
    .\.venv\Scripts\python.exe -m research.phase37.pending runs/phase37-qvkiju0i
    .\.venv\Scripts\python.exe -m unittest discover -s tests
