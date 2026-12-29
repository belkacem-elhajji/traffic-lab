# Phase 33 — Lifting the intervention cutoff on trace 1833

**The traffic controller cleared all 1427 vehicles. The warning controller delayed the J2 blockage by 29 seconds and left exactly the same 430 vehicle IDs unfinished as the baseline.**

| Controller | Extension | Arrived | Unfinished | Last J2 exit | End | Mean time outstanding |
|---|---|---:|---:|---:|---:|---:|
| Saved original | None | 997 | 430 | 2647 | 6000 | 2030.26 |
| Traffic | J1 at 2141 | 1427 | 0 | 3620 | 3689 | 1159.99 |
| Warning | J2 at 2637 | 997 | 430 | 2676 | 6000 | 2030.26 |

Times are simulated seconds. Time outstanding includes free travel and counts unfinished trips through the 6000-second limit. Traffic reduced this measure by 870.27 seconds per scheduled vehicle. Its complete-trip delay averaged 1117.62 seconds with p95 2206.08, mean stopped time 226.65 and worst-origin mean delay 1717.28. Full-demand trip delay is unavailable for the two incomplete runs. No collisions or teleports occurred.

## Interpretation

The pressure score reached 55 against a threshold of 34 at J1, 41 seconds beyond the old window. This change preceded the original J2 blockage by 507 seconds. The warning intervened 11 seconds before the original blockage. The final persistent J2 occupants appeared from 2677 instead of 2648. Both incomplete trajectories ended with the same four vehicles inside J2, 138 halted on approaches and another 288 still pending. The 30-second extension shifted the timing without breaking that blockage.

This demonstrates a missed opportunity on one selected development trace. Site and timing changed together, so we cannot separate their effects or conclude that extending eligibility generally improves service. Test the cutoff change on independent training traces including normal recoveries before changing defaults.

## Verification

The two new simulations reused the Phase 31 route and SUMO seed 11833, phase rules, frozen Phase 15 A seed 11 at update 750 and one-extension budget. Eligibility lasted through the episode, retaining the 6000-second simulation limit. The override was scoped to this process and restored. Phase 31 files were unchanged. We verified saved evidence hashes, identical pre-intervention signal and queue histories, first eligible actions, actual 30-second extensions, frozen weights and trip counts. The traffic run retried its SUMO connection and completed. The warning run's incomplete-service failure is retained.

Base dc8912f, Python 3.12.16, CPU torch 2.9.1, SUMO 1.22.0. All 166 tests and 116 legacy hash checks passed. No training or final demand access. See results/phase33 and runs/phase33-qfrjxyqq.

    .\.venv\Scripts\python.exe -m research.phase33.pilot
