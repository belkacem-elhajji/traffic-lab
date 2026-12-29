# Phase 43 — Does the J1 correction protect secondary roads?

**No. Keep the correction off by default.** Directional network delay improved by 77.26 seconds per vehicle (12.6%), but side roads showed possible costs even there. In heavy traffic the penalty on both J1 side roads was large and consistent. The corrected policy also introduced the only timeout.

## Network performance

Mean trip delay in seconds per scheduled vehicle. Each column uses the same completed routes across all policies. The heavy column excludes route 2702 for every policy. Only the corrected model failed a run.

| Policy | Light (8) | Directional (8) | Heavy (7) |
|---|---:|---:|---:|
| Unchanged B | 35.74 | 614.28 | 1051.71 |
| Targeted correction | 34.25 | 537.02 | 1066.48 |
| Full J1 pressure replacement | 33.17 | 527.73 | 1091.09 |
| Fixed 30 | 30.34 | 668.91 | 1076.79 |
| Fixed 42 | 36.24 | 701.42 | 1031.60 |
| Actuated | 35.60 | 559.09 | 1075.73 |
| Max Pressure | 31.23 | 422.42 | 1130.50 |

- Light traffic changed by −1.49 s [−3.66, +0.44]. The side-road mean increases are small and uncertain. Local halted vehicle-seconds per scheduled vehicle rose on both approaches.
- Directional traffic changed by −77.26 s [−141.81, −15.87]. All eight route means improved, averaging over seeds. Five of 40 individual seed-route pairs were worse. Mean entry wait fell from 372.28 to 315.11 seconds, and completion at second 1500 increased from 56.24% to 58.88%. The worst-origin mean fell by about 140 seconds because −E6 benefited. That metric alone hides the local cost at J1.
- Heavy traffic changed by +14.77 s [−34.09, +63.27] on common completions. All eight routes including failures averaged 1089.39 seconds outstanding under B versus 1142.33 under the correction, a paired change of +52.93 [−21.60, +220.42]. Mean entry wait increased from 761.37 to 810.82 seconds. An overall heavy-traffic improvement was not demonstrated.

## Who gained and who waited?

Seconds per vehicle, corrected minus unchanged B. Brackets give paired 95% intervals. For the main road, E0, mean delay changed by −3.67, −80.82 and −86.97 seconds from light through heavy. Both side roads had higher mean delay in every regime.

| Traffic | Side road | B mean → corrected | Mean change | p95 change |
|---|---|---:|---:|---:|
| Light | −E2 | 37.58 → 39.73 | +2.15 [−2.82, +7.15] | +3.54 |
| Light | −E3 | 31.84 → 34.05 | +2.21 [−1.33, +6.12] | +0.68 |
| Directional | −E2 | 82.88 → 98.04 | +15.16 [−27.55, +64.21] | +30.47 |
| Directional | −E3 | 68.13 → 73.26 | +5.12 [−12.20, +25.90] | +3.90 |
| Heavy | −E2 | 1392.10 → 1623.64 | +231.54 [+125.09, +334.87] | +344.03 |
| Heavy | −E3 | 348.50 → 492.37 | +143.87 [+62.40, +225.27] | +255.23 |

Under heavy demand, mean cross-street green fell from 38.53 to 31.00 seconds. The correction canceled 1411 extensions across 40 runs. Side-road entry wait rose by 253.03 seconds on −E2 and 122.45 on −E3 across all eight routes. The seed-averaged entry wait increased on **every heavy route on both approaches**. Serving the main road more frequently while entry queues build on side roads is consistent with the results. The experiment does not isolate a particular canceled extension.

As a secondary check, pair the same vehicle IDs within each route and model seed. Among the 39 fully served heavy pairs, 6947 of 9646 vehicle observations on −E2 (72%) and 4765 of 9292 on −E3 (51%) lost more than a minute. Only 585 and 359 respectively gained more than a minute. Those counts repeat demand across model seeds. They are descriptive, not independent samples. Including all 39 completed pairs yields mean changes of +221.87 and +140.47 seconds respectively, consistent with the common-route comparison.

## Failure on route 2702

With seed 71, unchanged B and the full J1 replacement both cleared. The targeted controller canceled 24 extensions and left 704 of 1405 vehicles unfinished at 6000 seconds, including 535 yet to enter. Of the unfinished vehicles, 178 originated on −E2 and 69 on −E3. This matched outcome implicates the policy change on this trace. The precise physical cause of noncompletion remains unverified. No collision or teleport occurred.

## Recommendation

Do not make this blanket override the new policy or reward target. Before training, compare a correction limited to sustained directional imbalance with a safeguard that protects side-road service when queues or waiting times build. Use pre-decision measurements only. First replay 2702 to localize the failure, then validate any frozen guard on independent traffic. Keep side-road completion and delay alongside network delay.

## Method

The five frozen Phase 41 B models (seeds 11, 23, 37, 53, 71, episode 30) made greedy decisions at green age 30. A choice adds 0, 5, 10 or 15 seconds, followed by three seconds of yellow. We compared three policies with the same weights per seed.

- B retains every model choice.
- Target cancels an extension only at J1 phase 0 when pressure on phase 2 is strictly higher. Pressure is incoming stopped vehicles minus mean downstream queues summed across the phase's incoming lanes. Equal pressure keeps the model's choice. The pressure difference is evaluated in exact thirds. The model still decides both J2 phases and J1 phase 2 on the evolving traffic.
- Full J1 replacement uses the Phase 42 graded pressure rule on both J1 phases. J2 stays with B. Fixed 30, fixed 42, actuated and standard max-pressure ran once per trace as references.

The validation panel uses 24 fresh demand seeds 2700–2723 cycling light, directional and surge (heavy). SUMO seeds equal trace plus 10000. Demand was generated once per trace. Within each trace we matched the route, network, simulator settings, zero warm-up, 1500-second demand horizon and drain to 6000. Each regime has eight independent demand draws and 40 paired model runs. Heavy traffic has a surge from second 375 to 1125. Only directional traffic has sustained dominant demand at E0.

## How to read the fairness checks

The J1 side roads are incoming edges −E2 and −E3, both served by phase 0. The entry origin is fixed before the decision. Mean trip delay is SUMO time loss plus departure delay. The p95 is the 95th percentile of vehicle delays within each origin and run, then averaged over traces and seeds. These include the whole journey, so downstream effects can influence them. Entry wait measures time outside the network. The stopped-area measure sums halted vehicle-seconds on the approach per scheduled vehicle. It describes local queue exposure.

With no agreed acceptable increase, the screening rule was strict. Check for any increase in mean or p95 delay or unfinished counts on either J1 side road. A positive point estimate flags a possible cost. An interval spanning zero is inconclusive. A smaller mean alone cannot certify fairness. The paired table includes all six origins, horizon completion, waits and tail measures. Positive changes in time are worse. Completion changes are percentage points.

Failures come first. Complete-trip measures use the same routes that every seed and policy cleared within the regime. Pending waits and time outstanding include every run, counting unentered or unfinished trips through second 6000. These are lower bounds on unfinished journeys. The sensitivity table also preserves individually complete pairs and all censored outcomes. Paired 95% percentile intervals use 5000 crossed resamples of the matched seeds and routes within regime. Repeated deterministic controllers do not contribute additional seeds. Estimates are exploratory, with eight routes per regime, overlapping comparisons and no multiple-comparison adjustment. Intervals cannot rule out rare failures.

## Evidence and reproduction

Base d6875a0, Python 3.12.16, CPU torch 2.9.1, SUMO 1.22.0. Collection took 343.4 seconds on five workers including parity. All 456 assignments were audited. One timeout, zero collisions and zero teleports. The audit checked matched inputs, pre-intervention signal and queue histories, model predictions, realized green durations, yellow clearance and per-origin trip accounting. An initial missing import and incorrect path expression in the audit were corrected before the successful audit. The simulations were unchanged. Native/scripted parity, 116 legacy hashes and 204 tests passed. No training or final test access.

Source runs/phase43-48q4idyx. Successful audit runs/audit43-s85tocmo, report runs/report43-idi8sr8r and vehicle pairs runs/vehicles43-vlt9algh. Earlier incomplete audit runs/audit43-2hwk_8yr retained. See results/phase43 for summaries, raw per-run and origin metrics, matching tables and manifests. Use the newly printed directories on repeat.

    .\.venv\Scripts\python.exe -m research.phase43.pilot
    .\.venv\Scripts\python.exe -m research.phase43.audit runs/phase43-48q4idyx
    .\.venv\Scripts\python.exe -m research.phase43.report runs/audit43-s85tocmo
    .\.venv\Scripts\python.exe -m research.phase43.vehicles runs/phase43-48q4idyx runs/audit43-s85tocmo
    .\.venv\Scripts\python.exe -m unittest discover -s tests
