# Phase 42 — Why Agent B loses under directional demand

**Agent B still lost when pressure had exactly the same four actions and decision schedule.** On 12 fresh validation routes, the matched pressure controller saved 118.52 seconds per scheduled vehicle [66.94, 172.66]. Replacing B only at J1 saved 102.80 [55.16, 151.99]. The clearest opportunity is to stop extending J1 cross traffic while the main approach waits.

## Results on fresh routes

Each learned or hybrid mean covers five frozen seeds on each of 12 routes. Deterministic rules ran once per route. All routes cleared. Time columns are seconds per scheduled vehicle. Completion is the percentage arrived when scheduling ended at 1500 seconds.

| Policy | Mean delay | Mean entry wait | Completion | Worst origin mean |
|---|---:|---:|---:|---:|
| Agent B | 699.02 | 417.79 | 53.45% | 1426.85 |
| Matched pressure at J1, B at J2 | 596.22 | 348.18 | 56.65% | 1210.78 |
| B at J1, matched pressure at J2 | 697.73 | 412.05 | 53.07% | 1372.85 |
| Matched pressure at both | 580.50 | 332.58 | 56.99% | 1221.35 |
| Pressure choosing only 0 or 15 | 572.60 | 322.88 | 57.04% | 1146.86 |
| Pressure every 5 s, cap 45 | 576.73 | 326.40 | 56.46% | 1166.92 |
| Pressure every second, cap 45 | 573.62 | 319.40 | 56.71% | 1135.64 |
| Original pressure, cap 60 | 496.63 | 258.58 | 59.47% | 1076.07 |
| Fixed 30 | 735.36 | 467.61 | 52.58% | 1359.05 |
| Fixed 42 | 783.31 | 491.28 | 45.80% | 1679.21 |
| Actuated | 657.77 | 395.20 | 50.25% | 1395.81 |

The matched rule beat seed-averaged B on all 12 fresh routes, saving 87.94 to 165.85 seconds. On the separate four historical routes B averaged 678.61, matched pressure 569.15 and original pressure 483.63. All 36 available historical comparisons reproduced identical trip records, queues and signal traces.

## Where the gap arises

**Green allocation at J1.** E0 feeds the principal directional stream into J1 phase 2. B gave this phase 49.28% of the first 1500 seconds, versus 54.34% for matched pressure and 60.19% for original pressure. Over complete green phases throughout the run, B averaged 42.14 seconds on the main phase and 37.00 across it. Matched pressure used 42.84 and 30.02. B's average wait to enter from E0 was 507.79 seconds, versus 398.42 under matched pressure.

The difference also appears on identical B observations. Before second 1500, the pressure rule would have switched immediately on all 1088 J1 cross-phase decisions. B extended 75.7% of them, averaging 5.87 extra seconds including zeros. On 1062 main-phase decisions B averaged 11.44 extra seconds versus pressure's 13.58. These shadow choices are diagnostic. Only the simulated policy replacements measure actual changes in delay.

**Which light?** J1 replacement helped on all 12 routes averaged over seeds and in all five seed means. J2 replacement saved only 1.29 seconds [−18.91, 23.00]. The effects interact through the connector. They cannot be treated as independent shares of the total. The experiment identifies a policy-level effect at J1. It does not isolate a particular training defect or prove that every cross-phase extension is harmful.

| Frozen seed | B | Replace J1 | Replace J2 |
|---|---:|---:|---:|
| 11 | 770.82 | 601.43 | 760.95 |
| 23 | 626.00 | 573.56 | 643.95 |
| 37 | 768.17 | 597.15 | 730.71 |
| 53 | 670.56 | 621.68 | 677.28 |
| 71 | 659.54 | 587.27 | 675.78 |

**Timing flexibility.** The overall B versus original pressure gap was 202.39 seconds [151.22, 255.38]. Moving from matched pressure to five-second reconsideration saved 3.77 [−8.23, 16.50]. Moving from five seconds to every second saved 3.11 [−6.44, 14.13]. Both intervals include zero. Raising the pressure controller's maximum green from 45 to 60 seconds with identical per-second reconsideration saved 76.99 [68.22, 86.59]. That last comparison measures what pressure can achieve with longer greens. It cannot predict how B would use a new action. Changing from the four-duration rule to reconsideration also changes how pressure translates to a duration.

## Protocol

- Agent B used Phase 41 episode 30 for each seed, loaded with restricted deserialization and verified against checkpoint hashes, input order, action order and 1920 training updates. No learning or exploration. Directional validation only. The original four routes were 2601, 2604, 2607 and 2610. Fresh routes were 2640–2651. Each route was generated once or copied from the original run. Matched seed equals route number plus 10000. No warm-up. Demand ends at 1500 and drain ends at 6000. Final test traffic stayed sealed.
- Both matched policies act once at green age 30. They choose 0, 5, 10 or 15 extra seconds then switch, preserving three seconds of yellow. The next local decision is 33, 38, 43 or 48 seconds later. Durations cause clocks to diverge across runs. Identical decision rules do not imply simultaneous wall-clock decisions after the first disagreement.
- Standard max-pressure is binary. For the primary matched rule, compute current minus opposing pressure using halted incoming counts less mean downstream queues, with equal turn weights. Choose 0 for negative advantage, 5 from zero through 2.5, 10 above 2.5 through 5, and 15 above 5. This is a fixed heuristic selected before observing results. The binary sensitivity check switches for negative advantage and otherwise holds for 15. Both produced substantially lower delay than B. Standalone matched pressure logs seed 11 shadow values for diagnostics only. Hybrid runs replace one controller throughout the episode.
- Report failure before complete-trip delay (SUMO time loss plus departure delay). The paired table includes p95, stopped time, worst origin, E0, queue tails, pending-inclusive entry wait, censored outstanding time and completion. Paired 95% intervals are percentile estimates from 3000 crossed resamples of common routes and model seeds, with deterministic baselines shared. Small development sample, no multiple comparison adjustment. No inference to other demand regimes.

## Verification and reproduction

Base 151709f, Python 3.12.16, CPU torch 2.9.1, SUMO 1.22.0. All 368 assigned simulations cleared. Zero collisions or teleports. Summed per-run elapsed time 1403.2 seconds across five workers, excluding parity and smoke tests. Native/scripted parity, 116 legacy checks and 200 tests passed.

The first collector exited with an assertion after simulations because it expected the fresh inference object's update counter to equal the checkpoint's training count. The loader correctly verifies 1920 training updates and the inference object correctly reports zero new updates. The corrected collector checks zero. The audit verified the original collector hash differs only in this assertion, reconstructed the index from all raw folders, checked every assignment and duration, recomputed pressure, reproduced frozen predictions and saved evidence hashes. The original top-level completion file is absent. The audit manifest is authoritative for this run. Two corrected smoke runs (B seed 11 and graded pressure, 2601) matched signals, queues, decisions and trips exactly.

Raw runs/phase42-qkcwqua3, audited runs/audit42-bt6agrju, smoke runs/smoke42-nslc4b91. Compact evidence in results/phase42. Use the printed directory on repeat.

    .\.venv\Scripts\python.exe -m research.phase42.pilot
    .\.venv\Scripts\python.exe -m research.phase42.audit runs/phase42-qkcwqua3
    .\.venv\Scripts\python.exe -m unittest discover -s tests

## Next experiment

Keep B frozen. Test a narrow J1 override that switches at age 30 only when cross traffic has lower pressure than the main phase. Preserve B's main-phase and J2 choices. Compare against B and the full J1 replacement on fresh directional, light and surge traffic. Check cross-street delay, worst origin and completion alongside E0 entry wait. This tests the proposed mechanism before changing the reward or expanding the actions.
