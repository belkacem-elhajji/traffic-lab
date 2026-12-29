# Phase 30 — Does the warning add value?

**The observed rescues did not require a warning.** Both extending green and coordinating switches cleared the three original failures at the warning and at all three tested non-alert times per trace. This supports sensitivity to timing. It does not show that the alert reliably picks a better time to intervene.

## Previous failures

| Timing strategy | Cleared at warning | Cleared at nearest no-warning match | Cleared at all no-warning attempts |
|---|---:|---:|---:|
| Original unchanged | 0/3 | 0/3 | Same three originals |
| Extend green | 3/3 | 3/3 | 9/9 |
| Earliest legal switches | 2/3 | 1/3 | 4/9 |
| Coordinate switches | 3/3 | 3/3 | 9/9 |

The nine attempts per strategy reuse three demands. Trace 1709 could not switch earlier at any tested time and retained 699 unfinished vehicles. On 1739 all interventions cleared. On 1758 the early rule at the warning advanced J1 by one second and cleared traffic. At the nearest two controls it changed neither light, leaving 979 unfinished. The third control changed timing and cleared. No tested early-switch schedule that actually changed the signals failed on these three cases.

## Recovered congestion controls

All 39 original recoveries cleared in every primary branch. Mean trip delay in seconds per scheduled vehicle, averaged equally across traces, was 1170.36 under the original controller.

| Intervention | Warning | No warning | Paired difference and 95% interval |
|---|---:|---:|---:|
| Extend | 1175.70 | 1132.99 | +42.71 [13.66, 70.96] |
| Early | 1156.67 | 1177.38 | −20.72 [−46.53, 7.67] |
| Coordinate | 1185.06 | 1203.62 | −18.56 [−50.82, 14.23] |

The extension difference was +24.91 s [1.10, 50.00] among nine close recovered matches. It was +9.76 s for ten earlier controls and +54.07 s for 29 later controls. The latter imbalance limits interpretation. Early switching changed 29 warning runs but only 20 controls. Its paired difference was −1.87 s across 15 pairs with equal realized shifts, including unchanged schedules. Subset estimates are exploratory.

## Match limitations

All primary matches shared the same demand stage and focal green phase. Forty of 42 matched focal age exactly, but only 29 matched the partner phase. The median time separation was 132 seconds. Warning moments had 7.9 more local halted vehicles on average. Only 10 pairs met every close-match criterion. Of the three failures, only 1758 had a close primary match. The comparison for 1709 had 12 more downstream halted vehicles. The comparison for 1739 had 22 more local halted vehicles and a different partner phase. Non-alert controls may fall before or after a warning and are selected retrospectively. No new traffic was used for confirmation.

## Design

We used the 42 Phase 28 surge traces where the persistent conflict indicator fired at a legal decision. Each trace contributed its original unmodified trajectory, the three verified Phase 29 first-warning interventions and the same three interventions at a selected no-warning time. This freezes demand, SUMO seed, initial history up to each intervention, signal rules and the Phase 15 A seed 11 update-750 controller. The underlying setup includes the scheduled prelude and J1 HOLD from Phase 28. No new traces or final evaluation demand were used.

We selected one comparison time per trace before simulating the new interventions. It had to be 30–300 seconds from the alert on the original timeline, at the same light and green phase, with a legal choice, both lights green, and a feasible common switch time. The persistent indicator had to be absent on both lights throughout the ten seconds ending at the chosen decision. The selection uses the baseline trajectory, so it is a retrospective control rather than an online policy.

The squared-distance score scales differences in time, focal age, partner age, local halted vehicles, downstream halted vehicles and network halted vehicles by 150, 5, 10, 15, 8 and 25 respectively. Partner phase and demand stage mismatches each add four. Stages split at 375, 1125 and 1500 seconds. Ties favor earlier times. Close pairs share both phases and demand stage, differ by at most 200 seconds, 5 and 10 seconds of green age and 20, 10 and 30 vehicles respectively. We also selected the next two controls at least 30 seconds apart for each previously failed trace. These repeated controls are for sensitivity only.

The actions extend the focal green to 60 seconds, switch each light at its earliest legal time, or synchronize both switches at their earliest common legal time. Intervention ends after those switches and the original decision logic continues. Actual changes can differ with the clock and the original action. In particular, switching early sometimes reproduces the baseline exactly. Each simulated branch was checked against its own unchanged prefix and scheduled switches. Complete signal matches also required identical queues and trips.

## Evidence and uncertainty

Each paired.csv row contains all three outcomes and actual timing changes. Difference means warning minus no-warning. Negative values favor warning timing for delay and burden. Delay is mean trip timeLoss plus departure delay per scheduled vehicle, reported only for complete pairs. Burden is time from scheduled departure to arrival or the 6000-second cutoff, including pending vehicles and free travel. It retains all timeouts. Results also cover completion, queue tails, stopped time, worst origin and p95 delay. Intervals use 10000 paired bootstrap resamples of traces. Only three baseline timeouts and one frozen controller are available. Repeated timings and intervention types are dependent. Secondary subsets are descriptive.

The study tests selected timing changes under matched demand. Conditions at two times cannot be identical, and a no-warning intervention may precede or follow a real warning on the unmodified trajectory. These comparisons cannot establish a causal effect of the sensor readings themselves or the performance of an independently deployable policy.

## Recommendation

Keep the indicator for diagnostics. Before using it as a training signal, compare a frozen warning policy with a clock and traffic-based intervention policy on fresh training traces, with both policies deciding from past observations only. Match intervention frequency and actual switch changes, count no-ops, and evaluate all traces including those with no alerts. Keep the final split sealed.

## Reproduction

Base ae35ad5, Python 3.12.16, CPU torch 2.9.1, SUMO 1.22.0. Five workers completed 144 new simulations in 192.0 seconds including selection and parity. The audit rechecked 126 warning branches and 42 originals. No collisions or teleports in the new branches. All 158 tests, simulator parity and 116 legacy hash checks passed. No training. Use fresh printed paths on repeat.

    .\.venv\Scripts\python.exe -m research.phase30.collect
    .\.venv\Scripts\python.exe -m research.phase30.audit runs/phase30-p6jivue8
    .\.venv\Scripts\python.exe -m research.phase30.sensitivity runs/audit30-4mntx77o
