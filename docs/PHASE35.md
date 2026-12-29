# Phase 35 — Two failures of the pressure extension rule

**1948 cleared when the J2 extension was removed. On 1943 almost all additional delay came from later entry into the network.** Both findings apply to these selected simulation traces.

## 1948 — Matched replay

The pressure score was 55 against the threshold of 34. At second 789, the frozen original controller switched J2 out of phase 2 after 30 seconds. Phase 34 held for another 30 seconds. Both saved eligibility settings had the same action and outcome. The single new replay disabled the one optional extension and retained the underlying frozen controller. We verified identical demand, SUMO seed 11948, configuration, weights, queues and signal history before intervention against both saved runs. Subsequent choices still responded to the resulting traffic.

| Measure | Switch at 789 | Extend to 819 |
|---|---:|---:|
| Arrived / scheduled | 1474 / 1474 | 467 / 1474 |
| Pending plus active at cutoff | 0 | 1007 |
| End, simulated seconds | 3777 | 6000 limit |
| Mean seconds outstanding through cutoff | 1148.05 | 3575.55 |
| J2 exits within 60 seconds | 26 | 21 |
| J2 exits within 300 seconds | 114 | 117 |
| J2 exits within 600 seconds | 185 | 140 |

The extension was a causal difference for gridlock on this deterministic trace. J2 last discharged at 1195 and the final persistent internal group was present from 1254. The temporary throughput recovery at 300 seconds shows why a single short window cannot explain the eventual lock. The comparison does not identify a unique later vehicle conflict or establish that all extensions are harmful. The completed run averaged 1105.13 seconds of trip delay. The incomplete run has no full-demand delay estimate. Time outstanding counts scheduled departure to arrival or cutoff, including pending trips and free travel.

## 1943 — Why the delay rose

Both existing branches served 1464 vehicles. At second 2200 the pressure score was 36, just above the threshold. J1 kept phase 2 green until 2230 instead of switching. All demand was already scheduled, but only 1020 vehicles had entered. The remaining 444 could still accumulate departure delay.

- Over those 30 seconds J1 recorded 13 exits instead of 12, but the opposing −E2 queue ended at 25 halted instead of one. The −E1 queue toward J1 also grew to 36 versus 29.
- Within 60 seconds, J1 recorded 16 exits versus 23. By 120 seconds the extended branch had admitted 1041 vehicles versus 1058. At that point its on-road halted count was actually lower (79 versus 85). Counting only visible queues would miss the extra waiting outside.
- By 600 seconds, 19 fewer vehicles had entered and 23 fewer had arrived. Clearance took 43 seconds longer. The recorded sequence supports delayed opposing service and reduced admissions. It does not isolate a single downstream interaction as the cause of each delayed departure.

Mean delay increased from 1089.57 to 1102.67 seconds per scheduled vehicle. Matching trip IDs and decomposing the SUMO metric gave +12.954 seconds of departure delay and +0.145 seconds of on-road time loss, or about 99% of the net increase before entry. P95 delay rose 44.52 seconds. Total added delay was 19175.94 vehicle-seconds (5.33 vehicle-hours). 493 trips worsened and 120 improved using a 0.005-second tolerance.

| Origin | Vehicles | Change in mean delay, s |
|---|---:|---:|
| −E6 | 232 | +31.96 |
| −E4 | 270 | +28.39 |
| −E2 | 261 | +22.89 |
| −E3 | 227 | 0.00 |
| −E5 | 232 | −1.05 |
| E0 | 242 | −6.76 |

## Recommendation

Keep the existing defaults. Test shorter extensions against immediate switching using the same pre-action states, including the beneficial 1833 case and ordinary recoveries. Track pending demand and approach-level delay alongside junction throughput. Validate on independent traffic before adopting a rule. No training was run.

## Reproduction

Base 990287a. Python 3.12.16, CPU torch 2.9.1, SUMO 1.22.0. One new simulation (8.36 seconds in the evaluator), no collisions or teleports, 172 tests passed and 116 legacy hashes verified. No final traffic access. Substitute the newly printed folder on repeat. For offline analysis alone run the second command. The normal label in the evidence means no extension. Local exit counts are distinct from completed trips.

    .\.venv\Scripts\python.exe -m research.phase35.replay
    .\.venv\Scripts\python.exe -m research.phase35.audit runs/phase35-smi71s24
