# Phase 44 — Why 2702 failed and what the J1 guard changed

**Keep unchanged B as the reference.** The guard protected both J1 side roads in all 40 fresh heavy runs by leaving B's decisions unchanged. It did not establish a directional benefit or lower main-road delay. No model was trained and no default was changed.

## What happened on 2702

The Phase 43 failure reproduced with seed 71. The J1 rule canceled 24 extensions, beginning at second 30. A lasting blockage formed at J2. Both signals continued switching, so missing greens do not explain the lack of discharge.

| Second | Evidence from the failed replay |
|---:|---|
| 1815 | v607_5 entered the J2 through movement toward J1 and stayed through the cutoff. |
| 1828 | v485_1 entered a conflicting left turn from the connector. There were 32 halted vehicles on the link toward J1. |
| 1852 | Last monitored J2 exit. |
| 1888 | Five vehicles were trapped inside J2. The reverse connector toward J2 had 36 halted vehicles. |
| 1950 | The J2-to-J1 queue had fallen to zero, while the link toward J2 had 38 stopped vehicles. The internal blockage persisted. |
| 2043 | Last network arrival. At second 6000, 704 of 1405 vehicles were unfinished, including 535 pending entry. |

From second 1888 onward J2 switched 108 times and showed 1890 seconds of cross-street green and 1898 of main green. This supports a persistent internal conflict and spillback explanation. The data do not establish which exact right-of-way interaction kept each vehicle trapped. With unchanged B the two focal vehicles reached those internal lanes at seconds 1922 and 2064, separately, and both finished.

**Timing mattered.** Restoring any one of the first 23 canceled extensions, then returning control to the Phase 43 rule, cleared all vehicles. The last successful restoration was five seconds at 1834. The two focal vehicles were already inside J2. They left their internal lanes after seconds 1888 and 1905 in this branch, and the network cleared at 3471. Restoring 15 seconds at 1910 left the same five occupants trapped and 704 unfinished. There were no other cancellation decisions between these two tests. They do not pinpoint a universal deadline. The result implicates the sequence of signal timings rather than any unique cancellation.

The guard made zero changes on 2702 and reproduced B's trips and signals, clearing at 3525. It avoided the failed sequence. It did not actively recover an established lock.

## Fresh validation results

Mean trip delay in seconds per scheduled vehicle, using all eight routes per regime for these three complete policies. All 120 runs of each policy cleared.

| Traffic | B | Phase 43 correction | New guard | Guard changes / affected runs |
|---|---:|---:|---:|---:|
| Light | 36.09 | 34.41 | 36.09 | 0 / 0 of 40 |
| Directional | 647.11 | 572.20 | 643.12 | 47 / 19 of 40 |
| Heavy | 1071.80 | 1063.07 | 1071.80 | 0 / 0 of 40 |

The only fresh timeout was standard max-pressure on surge 2823 with 1159 unfinished. The all-controller summary therefore uses seven common heavy routes for complete-trip metrics (B and guard 1068.38, Phase 43 correction 1057.39). It retains all routes for completion and censored service. No runs were discarded from the evidence.

**Directional.** Mean paired change was −3.98 seconds [−13.93, +1.77]. Eleven runs improved, eight worsened and 21 stayed unchanged. The main road E0 changed by +1.82 [−10.37, +16.38]. Mean changes on −E2 and −E3 were +4.51 [−2.70, +18.20] and +2.61 [−2.26, +11.02]. Their p95 changes were +10.53 and +1.74. The signs fail the strict no-increase screen, although these small effects are uncertain. The direct main-road advantage remains unproven.

**Heavy side roads.** Across all eight fresh routes, the earlier rule improved the network average slightly at a substantial local cost. The guard preserved B's signals, queues and trip records exactly.

| Origin | B mean | Phase 43 mean | Guard mean | B p95 | Phase 43 p95 | Guard p95 |
|---|---:|---:|---:|---:|---:|---:|
| −E2 | 1459.89 | 1588.17 | 1459.89 | 1854.71 | 2065.97 | 1854.71 |
| −E3 | 418.91 | 507.57 | 418.91 | 842.22 | 970.74 | 842.22 |

## Why the guard rarely acted

On directional trajectories there were 1141 occasions when the older rule would have canceled B's proposed extension on the observed state. In sequential checks, 50 lacked sufficient history, 1011 fell below the sustained E0 threshold, 12 had sustained side queues, 11 had stopped vehicles on a side road, 10 were within the cooldown and 47 triggered. Under heavy demand 32 lacked history, 963 fell below the main threshold and the remaining 353 were blocked by side backlog. These are counts on the guard's own trajectory. They differ from the actual Phase 43 policy because earlier decisions change later states.

**Next experiment.** On stored observations, compare sustained E0 queue length with directional demand imbalance, including the backlog outside the network. Determine whether the guard misses directional demand because it measures only stopped vehicles already on E0. Keep the two side-road checks. Freeze any revised trigger before independent simulation. Do not select thresholds on 2702 or train on the current rule as an optimal action label.

## Protocol

Prior case 2702 and the fresh panel serve different purposes. The case is a known failure, used to explain how timing changes the outcome. The fresh comparisons use routes 2800–2823, cycling light, directional and surge on the validation split. All 24 routes were generated once. SUMO seeds equal trace plus 10000. No warm-up. Demand ends at 1500 and drain ends at 6000. The final test split stayed sealed.

For the known case, rerun B, the Phase 43 target and the guard with passive internal-lane monitoring. Reproduce the original and failed trajectories against stored queues, signals and trip records. Starting from the failing policy, test each canceled extension separately. Verify identical state and pre-decision queue and signal histories, keep B's proposed duration at that one decision, then resume the Phase 43 rule. Later actions respond to the changed trajectory. These estimate the effect of restoring a choice with that continuation, not a pure shift with subsequent actions locked. The first pair marker is calculated retrospectively from conflicting occupants still present at 6000. It is not a real-time warning or proof that the blockage was already irreversible.

For each fresh scenario compare unchanged B, the Phase 43 target and the guard on frozen episode 30 B checkpoints, seeds 11, 23, 37, 53 and 71. Each policy has 40 paired runs per regime. Fixed 30, fixed 42, actuated and max-pressure each run once per route. Learned models choose 0, 5, 10 or 15 extra seconds at green age 30, then switch with three seconds of yellow. The target cancels an extension only at J1 phase 0 when main-phase pressure is strictly higher. Pressure is incoming stopped count less mean downstream queues, summed across phase lanes.

The guard retains those conditions and adds all of the following fixed requirements. E0 must average at least 12 stopped vehicles over the last 120 completed seconds. Each side approach must average at most five stopped vehicles over that interval and have none stopped now. At least 120 seconds must have elapsed since the previous cancellation. No action is changed before a full history is available. These are exploratory thresholds selected before the panel. They use past and current queue counts, with no route labels or future arrivals. A stopped queue can miss vehicles waiting to enter the network or still moving toward a light. Protection is assessed from outcomes.

Network delay is SUMO time loss plus departure delay per scheduled vehicle. Each origin's p95 is calculated within each run and then averaged. An origin's trip delay includes downstream roads. Stopped area measures halted vehicle-seconds on the approach per scheduled vehicle. Compare each J1 side approach separately, screening for increases in mean, p95 and unfinished counts. No acceptable deterioration was assumed. Complete-trip statistics use the same complete routes across controllers. Entry wait and outstanding time include all scheduled vehicles through the cutoff. Positive delay differences are worse. Crossed bootstrap intervals use 5000 resamples of matched seeds and routes within regime. The eight independent routes per regime and multiple comparisons limit inference. Identical trajectories imply zero observed change on this sample and cannot establish general safety.

## Evidence and reproduction

Base e0f4a1b, Python 3.12.16, CPU torch 2.9.1, SUMO 1.22.0. Fresh panel took 360.1 seconds with five workers, including parity. The 27 diagnostic runs used a separate two-worker process pool. All 456 fresh assignments and the 27 diagnostic outcomes were verified. Zero collisions or teleports. Native/scripted parity, 116 legacy checks and 206 tests passed. Earlier archives remain intact.

Raw runs/phase44-_u7lv63x, runs/diagnose44-om11ld4z, runs/audit44-_uzsj8hn, runs/report44-5dpk6fwx, runs/detail44-i_0tc0v3. In results/phase44, target means the Phase 43 rule, guard means the new policy and B is unmodified. The diagnosis and timeline files describe 2702. The paired, origins and activity files describe the fresh panel. Substitute freshly printed folders on repeat.

    .\.venv\Scripts\python.exe -m research.phase44.pilot
    .\.venv\Scripts\python.exe -m research.phase44.diagnose
    .\.venv\Scripts\python.exe -m research.phase44.audit runs/phase44-_u7lv63x
    .\.venv\Scripts\python.exe -m research.phase44.report runs/audit44-_uzsj8hn
    .\.venv\Scripts\python.exe -m research.phase44.detail runs/phase44-_u7lv63x runs/diagnose44-om11ld4z
    .\.venv\Scripts\python.exe -m unittest discover -s tests
