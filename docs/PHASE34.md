# Phase 34 — Does removing the cutoff prevent gridlock?

**No added rescues and no new failures in 80 matched pairs.** Both versions cleared 79 traces. Only six used a late extension. The selected Phase 33 rescue on trace 1833 did not recur in this fresh panel. This test supports keeping the current experimental default while investigating the remaining failure.

| Outcome | Through 2100 s | Full episode |
|---|---:|---:|
| Green extensions | 45 | 51 |
| Gridlocked runs | 1 | 1 |
| Vehicles unfinished | 1007 | 1007 |
| Mean delay per vehicle, 79 shared completions | 974.52 s | 974.14 s |
| Mean outstanding time, all 80 traces | 1049.25 s | 1048.88 s |
| Collisions / teleports | 0 / 0 | 0 / 0 |

## Which cases changed?

All 12 directional and eight light pairs were identical. Of 60 surge traces, 54 also matched exactly. In total 45 pairs used the same early extension and 29 never intervened. None of the six late extensions occurred on a failing cutoff trace. We cannot estimate how often a late extension would rescue an otherwise failing run.

Trace 1948 gridlocked at J2 under both versions. Both had used the single allowed extension on J2 at second 789. The last local exit was at 1195, with persistent blockage from 1254. At cutoff 813 vehicles were pending and 194 were still on the road. Eligibility beyond 2100 could not change this trajectory. This test does not establish whether the earlier intervention caused the lock.

## Delay on the six late interventions

| Trace | Light / second | Mean delay change | P95 change | Worst origin change |
|---|---|---:|---:|---:|
| 1905 | J1 / 2141 | −6.10 | +16.82 | +19.58 |
| 1915 | J1 / 2907 | −1.21 | +42.25 | +22.53 |
| 1925 | J1 / 2141 | −25.05 | −51.08 | +10.68 |
| 1926 | J2 / 2373 | −7.18 | −16.92 | −48.06 |
| 1929 | J1 / 3460 | −3.30 | −35.74 | −6.46 |
| 1943 | J1 / 2200 | +13.10 | +44.52 | +28.39 |

Mean delay fell by 4.96 s on the six affected traces (95% interval −14.47 to +3.97). The worst origin mean rose by 4.44 s (−18.58 to +21.55). Across all 79 shared completions the mean delay change was −0.38 s (−1.18 to +0.27). The all-trace outstanding time change was −0.37 s (−1.18 to +0.25). These data establish neither consistent improvement nor absence of harm.

## How the test was run

We fixed the design before collecting outcomes. We generated 80 new training-split traces once each, then ran both versions separately. Surge demand used 1900–1959, directional 1960–1971 and light 1972–1979. SUMO seeds equal trace + 10000. We excluded the selected 1833 case and all previous study traces. The demand mix emphasizes stress cases. Overall averages weight traces equally and reflect this mix.

Both versions used the Phase 31 traffic controller. This retained its scheduled prelude, common J1 HOLD and frozen Phase 15 A seed 11 at update 750. The traffic rule uses pressure on green approaches minus pressure on opposing approaches. Each side scores three times the halted vehicles minus downstream queue counts over possible turns. At an advantage of at least 34, an intended switch at green age 30 can be delayed until age 60. Each run permits only one such extension. Yellow remains three seconds. The cutoff version allows that decision through second 2100 inclusive. Full eligibility lasts through the 6000-second episode limit. No second extension was allowed after an early action.

The audit checks paired routes, SUMO seeds, configurations, frozen weights and zero exploration. It reconstructs the first qualifying switch and verifies the realized extension, pre-action signals and queues. Pairs without an extra late action must have identical signals, queues and trip records. The late-action subset describes where removing the cutoff actually changed control. This subset is small and should not be extrapolated to all traffic.

## Measures and limitations

All incomplete runs count as failures. Gridlock requires unfinished demand, no network arrival or local discharge in the last 300 seconds and two or more persistent internal occupants at the affected light. Scheduled time outstanding includes pending trips, travel and waiting, capped at 6000 seconds for unfinished vehicles. Trip delay measures timeLoss plus departure delay on shared completions only. Worst-origin delay uses the largest origin-specific mean in each run, so the worst origin can change. Queue tails and horizon completion stop at 1500 seconds and cannot capture effects of late actions.

Changes are full minus cutoff in seconds unless noted. Positive delay differences are worse. Paired 95% percentile intervals resample traces 10000 times. The exact two-sided paired sign test uses only discordant timeout outcomes. Sparse or absent failure differences do not demonstrate equivalence. There was no predetermined non-inferiority margin. The study covers a single frozen model seed and network. No new training or final evaluation demand was used.

## Recommendation and reproduction

Isolate the J2 extension at second 789 on 1948 against a no-extension control before considering repeated interventions. Include 1943 to diagnose the late cost. Reserve independent demand for any subsequent policy confirmation. No changes were made to the original controller defaults.

Base be31e9e, Python 3.12.16, CPU torch 2.9.1, SUMO 1.22.0. Collection took 302.1 seconds with five workers including parity. All 170 tests and 116 legacy hashes passed. Use newly printed directories on repeat. See changes.csv for trace differences, paired.csv for group estimates and runs.csv for raw summary metrics.

    .\.venv\Scripts\python.exe -m research.phase34.collect
    .\.venv\Scripts\python.exe -m research.phase34.audit runs/phase34-37r63fkb
    .\.venv\Scripts\python.exe -m research.phase34.detail runs/audit34-loj9np0r
