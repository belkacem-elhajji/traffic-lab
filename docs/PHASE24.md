# Phase 24 — Paired replay under two frozen controllers

**The lower-delay action reversed at 21 of 59 common complete starts (35.6%, 95% interval 24.1–48.3%).** Keep return targets separate by controller. In light traffic the delay differences were often small. Under surge demand the choice of continuation had a much larger effect.

| Demand | Reversals | Mean absolute change in SWITCH minus HOLD delay, s/vehicle |
|---|---:|---:|
| Light | 7/20 | 0.73 |
| Directional | 5/20 | 13.50 |
| Surge | 9/19 | 45.64 |
| Overall | 21/59 | 19.52 (14.44–24.75) |

## Coverage and quality

All 60 physical starts matched across controllers. Of these, 43 had near-balanced pressure and 17 needed the fallback. There were 20 light starts. Counts range from 1 to 92 stopped vehicles. There were 239 completed simulations out of 240 and no collisions or teleports. On surge trace 1408 at J1, reference HOLD left 868 of 1432 vehicles unfinished at 6000 s, including 675 pending. Reference SWITCH cleared at 3982 s. Both alternative branches cleared. The reference pair is in excluded.jsonl. Complete-case comparisons omit this important failure and may understate the impact of switching controllers.

| Check | Reference | Alternative |
|---|---:|---:|
| Complete pairs | 59 | 60 |
| Accepted near-balanced | 42 | 43 |
| Verified windows | 590 | 600 |
| Terminal branches per long encoding | 41 | 41 |
| Terminal branches at 120 s | 0 | 0 |
| Later switches / free choices including censored run | 14096 / 14479 | 6884 / 115013 |
| Queue .995 at 120 s agrees with lower delay | 35/59 | 36/60 |
| Outstanding .9995 at 1800 s | 52/59 | 57/60 |
| Outstanding 1 at 1800 s | 54/59 | 56/60 |

The reference expansion with Phase 23 totals 219 pairs across 110 traces and 50 near-balanced starts. J1 has 218 action rows and J2 has 220, well below 2048 per learner. Expanded reference RMS divisors in encoding order are 1, 2.5413, 2.9285, 21.6993 and 33.2138. The archive contains only the new data. See quality/calibration.csv for separate panels and per-light values, sensitivity.csv for intervals and each controller's agreement and service tables for baselines and fairness.

**Next experiment** — Diagnose trace 1408 using the saved queue, signal and trip records. Check for blocked exits and starvation before choosing a collection controller. Extend coverage of late drain decisions for 120-second terminals. Keep training paused. Repeated sampling would add no independent traces.

## Design

Thirty fresh training traces (1400–1429 with SUMO seed trace + 10000) cycle through light, directional and surge demand. Each trace supplies one intervention per junction. The target follows a 55-second clock until the first eligible free decision. The partner follows Phase 15 A seed 11 through that second. At the target, force HOLD or SWITCH once. From the following second both lights follow one frozen, greedy update-750 controller. The reference is Phase 15 A seed 11 and the alternative is Phase 17 balanced seed 37. These change both seed and training history. This comparison cannot isolate a replay treatment effect.

Split light starts evenly between searches from 400 and 1420 seconds per junction, requiring at least one stopped vehicle and absolute pressure gap below five, relaxing both at 1440 until 1460 exclusive. Other searches start at 400 or 650, require ten stopped vehicles and the same gap condition, relaxing to five vehicles regardless of gap from 1150 until 1400 exclusive. This deliberately selected panel is unsuitable for estimating normal traffic prevalence.

## Checks and interpretation

Compare the physical snapshot, observation, route, simulator configuration, prehistory and partner action within each pair. Across controllers check the same snapshot and signal and queue history through each forced intervention. Check actual greedy choices individually, frozen weights, clearance, legal successors and independently recomputed returns. Keep timeouts in service accounting and exclude both actions from replay if either times out. Each trace stays in one of five folds across both junctions, actions and controllers.

Delay contrasts are SWITCH minus HOLD in seconds of trip timeLoss plus departure delay per scheduled vehicle through clearance. Negative favors switching. A reversal requires opposite strict signs, counting ties within 1e-8 separately. Intervals use 5000 stratified bootstrap draws of traces, keeping both junctions together. They describe trace variation conditional on these controllers. Agreement tables score one decision at the anchor including fixed 30/42, actuated and pressure rules. They do not compare whole-policy performance. Return comparisons reuse the same trajectories as delay.

The five encodings preserve Phase 23 semantics. Use queue cost at .995 for 120 or 1800 seconds, then outstanding vehicle cost for 1800 at .995, .9995 or 1. Stop at the first free decision at or beyond the window, or earlier on clearance with zero bootstrap. Calibration divides each observed-return RMS by the pooled original 120-second RMS within the named panel. Fit scales on training folds only for any later held-out analysis.

## Reproduce

Base c8f3e38, Python 3.12.16, CPU torch 2.9.1, SUMO 1.22.0. Collection took 217.2 seconds with five workers. Simulator parity, 116 legacy hashes and 131 tests passed. No training or final demand access. See the project README for regeneration commands. Extract the archive and run both checks with standard Python.

    python loader.py reference
    python loader.py alternative

Use loader.pairs or loader.batches on one directory at a time. Action 0 means HOLD and 1 means SWITCH. Keep pairs intact and use the same leave_out fold across controllers. Set held=True to read the omitted traces.
