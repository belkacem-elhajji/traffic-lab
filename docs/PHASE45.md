# Phase 45 — Can entry backlog identify fair opportunities at J1?

**Keep frozen B unchanged.** Backlog identified demand the old halted-vehicle threshold missed. All three new rules raised observed mean and p95 delay on both J1 secondary roads in directional traffic. None passed the planned fairness check. The network estimate is promising but uncertain.

## Directional traffic

Each row averages eight matched traces, with five checkpoint seeds for learned policies. Delay includes timeLoss and departure delay in seconds per scheduled vehicle. Changes count canceled extensions. Brackets give exploratory 95% paired percentile intervals from 5,000 draws resampling trace columns and model rows independently, retaining paired policies. Repeated baseline values do not create extra traces. Small panels and multiple comparisons limit inference.

| Policy | Changes | Network mean | Difference from B | E0 mean | −E2 mean / p95 | −E3 mean / p95 |
|---|---:|---:|---:|---:|---:|---:|
| B | 0 | 671.89 | — | 619.38 | 100.85 / 229.67 | 81.98 / 187.91 |
| Phase 44 guard | 50 | 670.07 | −1.82 [−8.69, 3.23] | 620.62 | 109.15 / 252.06 | 87.94 / 204.72 |
| Relative demand | 201 | 658.26 | −13.63 [−36.48, 8.46] | 617.66 | 123.61 / 281.00 | 91.64 / 217.03 |
| Entry backlog | 356 | 646.75 | −25.15 [−51.02, 0.79] | 610.82 | 120.89 / 277.70 | 92.58 / 218.88 |
| Combined | 366 | 648.90 | −22.99 [−49.32, 3.14] | 609.42 | 123.63 / 281.83 | 91.54 / 216.88 |
| Fixed 30 | — | 741.22 | | 807.85 | 112.61 / 239.96 | 95.81 / 196.69 |
| Fixed 42 | — | 758.62 | | 715.96 | 89.43 / 201.89 | 81.75 / 190.74 |
| Actuated | — | 609.03 | | 563.16 | 100.37 / 242.99 | 87.53 / 217.27 |
| Max Pressure | — | 490.76 | | 366.31 | 125.93 / 323.47 | 72.27 / 196.88 |

Combined changed 34 of 40 directional runs. J1 main green share during demand rose from 49.67% to 50.76%. E0 delay changed by −9.96 s [−58.65, 35.15], with worse means for three of five seeds. The larger gain at −E6 (−73.37 s, including 65.56 s less entry wait) illustrates why the network result alone cannot establish priority for E0. Combined versus backlog alone was +2.15 s [−7.63, 12.46] network-wide.

The −E2 mean rose 22.78 s [−7.71, 47.64] across seven of eight trace means and all five seed means. The −E3 mean rose 9.56 s [−22.92, 28.87] across six trace means and four seed means. Their p95 increases were 52.16 and 28.97 s. Completion at 1,500 s fell 2.03 and 1.50 percentage points respectively. Entry waits barely changed on these roads. These estimates fail the observed no-increase criterion even though the intervals allow either sign.

Network entry wait fell from 406.08 to 385.29 s, p95 delay from 1763.96 to 1676.99 s, stopped time from 197.77 to 192.58 s and p95 queued vehicles from 109.93 to 109.10. Completion rose from 54.30% to 54.44% at 1,500 s. All scheduled vehicles ultimately finished. No collision samples or teleports.

## Why the rule fired

On 120 archived Phase 44 guard trajectories, 778 of 1,011 directional candidates rejected by the E0 average queue threshold had at least ten waiting to enter. Only 455 met the relative demand threshold. These repeated observations motivated the pilot and do not estimate benefits.

In fresh combined runs, 187 cancellations qualified on both signals, 165 on backlog alone and 14 on demand alone. Only 41 of 366 met the old E0 threshold. All 165 backlog-only cancellations occurred during drain. Of 190 cancellations before 1,500 s, 143 followed a side request within 15 s and 185 preceded one within 30 s. These are retrospective scheduled requests, not measured stop-line arrivals. A clear stopped queue can coexist with moving traffic. Timing shifts through subsequent cycles may also matter. The counts cannot attribute harm to individual switches.

Light and surge traffic reproduced B exactly (mean delays 35.57 and 1047.56 s). Of 1,381 surge candidates, 40 lacked history, 1,038 failed side queue checks, three had side backlog after passing those checks and 300 lacked a main trigger. This gives no evidence about active intervention safety in surge.

## Protocol and checks

Fresh validation 2900–2923 cycled light, directional and surge. The simulator seed was trace + 10000. No warm-up, 1,500 s demand, drain up to 6,000 s, 30–60 s greens and 3 s yellow. Frozen Phase 41 B episode 30 seeds 11, 23, 37, 53 and 71 ran greedily. J1 phase 0 at age 30 could cancel B's 5/10/15 s extension only when phase 2 had strictly greater pressure. J2 kept B. Require 120 s of history, 120 s between changes, each side clear of halted vehicles now and averaging at most five stopped over 120 s.

The prior guard needs 12 average E0 stops. New variants replace that threshold and veto any side entry backlog. Demand requires at least 18 E0 requests in [t−120,t) and at least twice both side counts combined. Backlog requires at least ten E0 requests due before t still outside. Combined accepts either. Demand also uses the shared side veto, so comparisons with the old guard change two conditions. The simulator supplies past requests and actual departures. Equivalent upstream measurements would be necessary outside this experiment.

The plan specified failures first, then combined versus B delay on shared completions and no increases in either side mean, p95 or unfinished count. All 696 assignments passed audit. Five workers ran 324 distinct trajectories in 256.7 s including setup and parity. Within a matched case, reuse required identical actions at every decision. The audit reconstructed counts from trip and route data, checked frozen predictions, pressure, switches, shared histories, settings, trip accounting and hashes. The unit suite passed 209 tests. No training or final test access.

## Next experiment

Use matched frozen branches to separate cancellations during active demand from those during drain. Compare keeping B's extension with shortening it by five seconds and canceling it. Stratify by recent side requests and moving vehicles observable at decision time. Check per-road mean, p95, completion and failures before proposing training. Keep future arrivals strictly retrospective.

See the experiment history for Phase 45 commands. In results/phase45, history covers Phase 44, coverage records candidate decisions, runs and origins hold individual outcomes, paired contains intervals and sensitivity lists paired cases. The evidence package excludes raw simulator files and checkpoints.
