# Phase 10 · Correcting exploratory actions with greedy trace cuts

**Keep the Phase 8 benchmark.** The corrected networks responded to more traffic edits, yet held green to the 60-second limit on 94–97% of completed green phases under directional and surge demand. Mean delay rose in every fully scored comparison with Phase 8. Four validation runs failed. The correction shortened the median return to eight seconds.

## Matched traffic outcomes

Mean SUMO time loss plus departure delay in seconds per scheduled vehicle. Each learned cell weights five seeds and four validation traces equally. Each baseline uses the same four traces once. The last column counts cleared runs across all three regimes. Any failure leaves the corresponding group without a delay score.

| Controller and target interval | Light | Directional | Surge | Cleared |
|---|---:|---:|---:|---:|
| Phase 8, 250 | 32.71 | 706.71 | 1120.60 | 60/60 |
| Greedy cut, 250 | 43.73 | Incomplete | 1247.02 | 56/60 |
| Phase 8, 1000 | 35.69 | 748.91 | 1144.89 | 60/60 |
| Greedy cut, 1000 | 45.25 | 765.36 | 1225.89 | 60/60 |
| Fixed 30 | 30.18 | 704.94 | 1115.58 | 12/12 |
| Fixed 42 | 36.65 | 744.12 | 1046.16 | 12/12 |
| Actuated | 35.53 | 619.06 | 1186.08 | 12/12 |
| Pressure | 30.35 | 461.83 | Incomplete | 11/12 |

On trace 2007, corrected 250 seeds 11, 23, 53 and 71 each served 529 of 976 vehicles by the cap. Of the 447 unfinished, 348 had yet to depart. The pressure baseline left 914 unfinished on surge 2002. All 150 new training simulations completed. We found zero collisions or teleports and all completed greens passed the 30–60 second timing check in validation. No real-world safety inference follows from this simulation.

### Paired uncertainty

Corrected minus corresponding Phase 8 control. Parentheses give exploratory 95% percentile intervals from 5,000 crossed bootstrap draws resampling seeds and traces independently while preserving pairs. Five seeds and four traces per regime limit precision. Completion is the change in percentage points at second 1,500, before draining. The cap column gives the corrected percentage of completed greens reaching 60 seconds, averaged across runs.

| Demand | Copies every | Delay change (s) | Completion change (pp) | At cap |
|---|---:|---:|---:|---:|
| Light | 250 | +11.03 (6.28, 14.98) | +0.47 (−0.37, 1.57) | 60.46% |
| Light | 1000 | +9.55 (2.11, 15.74) | +0.18 (−0.38, 0.82) | 75.13% |
| Directional | 250 | Incomplete | −2.90 (−6.10, −0.97) | 94.80% |
| Directional | 1000 | +16.46 (−21.55, 59.01) | +0.17 (−1.43, 1.83) | 96.18% |
| Surge | 250 | +126.43 (6.04, 269.43) | −1.55 (−3.49, 0.58) | 94.06% |
| Surge | 1000 | +81.00 (−43.82, 288.54) | −0.55 (−3.25, 1.47) | 96.82% |

In surge demand the worst origin's mean delay rose from about 1,740–1,744 seconds to 2,113–2,114 seconds. The 95th percentile network queue rose from 154–162 to about 181 vehicles. See summary.csv for stopped time, p95 delay and the full set of outcomes. effects.csv includes paired effects against each baseline. No complete-suite ranking is justified.

## Frozen policy sensitivity

The exact Phase 9 bank contains 4,418 original validation observations and 6,886 matched edits at fixed phase and age. We checked greedy actions against the new validation logs. On the common bank 19 of 20 networks flipped at least once, up from 5 of 20. The sole invariant corrected network was J2, period 1000, seed 37. Rates below are percentages of input pairs with a different chosen action. Both timers had zero flips.

| Edit | Phase 8 250 | Cut 250 | Phase 8 1000 | Cut 1000 | Pressure |
|---|---:|---:|---:|---:|---:|
| Red queue | 0.87 | 0.74 | 0.36 | 1.05 | 9.46 |
| Green queue | 0.27 | 0.69 | 0.10 | 0.74 | 13.73 |
| Reverse demand | 1.48 | 4.10 | 0.57 | 1.07 | 79.10 |
| Moving vehicles only | 0.19 | 0.83 | 0 | 0.38 | 0 |
| Downstream queue | 4.63 | 8.55 | 3.72 | 8.43 | 10.43 |

All 3,135 downstream flips moved toward holding. Only 11 of 162 red-queue flips moved toward switching. The edits measure responses to inputs, without establishing reachable trajectories or beneficial traffic effects. agents.csv gives Q-switch minus Q-hold margins and changes per seed, junction and regime.

## Design and verification

The intervention was a Watkins-style trace cut for each independent Double DQN. Keep the sampled initial action regardless of whether it is greedy. Build the usual Phase 8 window up to the first free choice at or beyond 120 seconds, or true completion. At each intermediate free decision recompute the current online greedy action at replay time. The continuation coefficient is 1 on agreement and 0 otherwise. Stop immediately before the first disagreement. Both actions are legal at these decisions. The signal controller handles compulsory green, yellow and forced releases inside intervals. The cache rejects invalid phases and ages. Ties resolve to hold.

For elapsed time T, sum interval rewards with factors 0.995 raised to each interval's start time relative to the sampled decision. Each interval already discounts its own seconds. At a cut or nonterminal endpoint add 0.995^T times the target network value of the online argmax. A true terminal endpoint contributes zero bootstrap. A cut before a later terminal still bootstraps. Omit unresolved short windows at the 6,000-second cap as in Phase 8. This deterministic greedy target needs no behavior propensity estimate. A random action agreeing with greedy is retained. The other junction's exploration, changes in visited states and replay distribution remain uncontrolled by this local correction.

We reused Phase 8 as the archived control. Each arm started from the identical episode-15 checkpoint for seeds 11, 23, 37, 53 and 71. The first paired episode matched signal and queue files byte for byte. SUMO 1.22.0, Python 3.12.16 and PyTorch 2.9.1+cpu. Route hashes, simulation seeds, reward, 15–128–128–2 architecture, Adam at 0.0003, batch 128, epsilon schedule and random streams matched. The first 15 training traces supplied the random warm-up, followed by 15 rollouts on demand 1015–1029, each with 150 optimizer updates per light. Each of 20 networks received 2,250 updates and nine or two target copies for periods 250 or 1,000. Evaluation used frozen episode-30 weights without exploration. Fixed 30, fixed 42 (native SUMO diagnostic), actuated and pressure measurements came from matched archived runs. No new test demand was opened.

The five single-threaded workers consumed 965.36 summed worker-seconds in training, including simulation and checkpoint I/O, versus 779.75 in Phase 8. This is a conservative wall-time accounting per worker, not a direct CPU counter. The guard was 345 seconds per seed. The full unit suite passed 59 tests including scalar versus batched returns, forced decisions, long prefixes, variable discounts, terminal and censored tails. SUMO parity matched 322 trips and 3,198 signal samples. The pilot checked 116 legacy hashes.

## Effective horizon

All 5,760,000 replay draws are counted, including repeated samples. Nominal duration below is measured on the corrected arm's sampled windows before cutting. It can exceed 120 seconds during compulsory signal intervals.

| Replay source | Draws | Nominal s | Effective s | Cut | Single interval | Reached 120 s |
|---|---:|---:|---:|---:|---:|---:|
| All | 5,760,000 | 133.17 | 19.26 | 98.09% | 38.60% | 1.03% |
| Random warm-up | 3,131,185 | 132.41 | 19.04 | 98.91% | 51.17% | 0.09% |
| Later episodes | 2,628,815 | 134.08 | 19.52 | 97.12% | 23.63% | 2.15% |

A single decision can include many seconds. Even after excluding the warm-up, almost all returns ended early. Warm-up supplied 54.36% of draws versus 65.30% in Phase 8 because the policies generated different numbers of free decisions. These comparisons estimate the combined effect of correcting and shortening the return under evolving replay distributions. They cannot isolate the effect of off-policy bias alone.

Only 3.86% of nominal draws were short terminal windows. Effective medians were 8 and 7 seconds for periods 250 and 1000 respectively. The pooled 95th percentile was 49 seconds. The full pilot took 325.89 seconds wall time including parity and validation, excluding the offline audit.

## Next experiment

First isolate duration in an offline diagnostic. On stored Phase 8 intervals and checkpoints, compare greedy cuts against random cuts matched on elapsed time, junction, episode stage and initial action. Measure switch versus hold value gaps and agreement with the existing Phase 7 interventions, reporting unmatched cases. If short targets favor holding regardless of how cuts are chosen, prioritize a way to preserve long credit assignment before any further training. This diagnostic alone cannot predict the result of retraining.

Reproduction commands are in the project README. The data archive includes the training ledger, draw histogram, frozen online weights, per-run outcomes, probes, plan and checkpoint hashes. Full local checkpoints and intervals remain in runs/phase10-sa3b9ayn. The analysis is in runs/analysis10-k9rrc0q8. No additional training was run.
