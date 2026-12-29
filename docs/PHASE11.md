# Phase 11 · What did greedy trace cutting change?

**Keep Phase 8 as the training benchmark.** The same short durations imposed without using the receiving network's action agreement reproduced most of the decline in target quality. The frozen study cannot identify the cause of the learned policies. A separate finding deserves investigation before further training. On the recorded branches, adding the endpoint value frequently reversed an otherwise useful reward comparison.

## What was measured

We verified the 116 legacy file hashes and used 20 episode-30 checkpoint pairs from Phases 8 and 10. We evaluated 120 recorded Phase 7 interventions, one per Phase 6 policy and validation trace. Each compares a one-second hold with an immediate switch lasting 33 seconds to the next free decision. The history, state and demand match within each pair. The original controller chose hold with at least five more halted vehicles on red. Both branches then followed the older Phase 6 controllers. This selected sample is unlike exploratory training replay. It cannot evaluate how the newer policies would actually continue after the intervention.

We reconstructed second-by-second halted and pending costs from queues, route schedules and departures. All reference and prefix rewards reconciled. The primary reference is discounted switch minus hold reward over 600 seconds. A positive gap favors switching. The secondary reference starts at second 180 relative to intervention and runs to 600 with the discount restarted. All target prefixes end before 180. This removes shared reward seconds, though the outcomes remain linked through traffic and policy. Trip delay comparisons use only the 118 pairs that cleared both branches. A reference based on the first 600 seconds misses later failures.

The branch references favor switching in 97/120 cases over 600 seconds, 86/120 later and 67/118 on whole-run delay. Always switching is therefore a strong diagnostic on these selected states. Only 77 distinct combinations of trace, intervention time, junction, phase and reference gaps occurred. Repeated states, overlapping outcomes and the five checkpoints per schedule do not supply independent trials.

## Exact duration control

Each intervention was scored by all five networks of each vintage with the corresponding target-copy period. The hard rule cuts before the first intermediate action that disagrees with that network's current greedy choice. The shuffled control gives each network the joint hold and switch stopping times from each of the four other seeds on those exact paths. It accumulates the uncorrected rewards to those legal endpoints and uses the receiving network's own Double DQN bootstrap. This permutation preserves the entire joint duration distribution within each intervention. It breaks the link to the particular critic's cut decision. Shared policy preferences remain. Only 35.1% and 25.3% of donor assignments changed a stopping time in Phases 8 and 10 respectively.

| Frozen critics | Full agreement | Shuffled | Hard | Shuffled − full, pp | Hard − shuffled, pp |
|---|---:|---:|---:|---:|---:|
| Phase 8 | 47.67% | 31.54% | 33.17% | −16.13 [−25.54, −5.75] | +1.63 [−0.92, +3.83] |
| Phase 10 | 55.00% | 51.58% | 51.83% | −3.42 [−10.83, +2.29] | +0.25 [0.00, +1.00] |

These are agreements with the 600-second reference. On the later segment, hard minus shuffled was +0.87 pp [−1.29, +2.92] and −0.08 pp [−1.17, +0.75]. Intervals are exploratory 95% percentiles from 5,000 crossed bootstrap draws over five source seeds and twelve traces, sampling four traces per regime. Both periods stay together. The crossed results average recipient networks and donors within each cell, conditional on this frozen panel. They do not measure retraining variability. Small clusters and selection limit precision.

### Check on logged training intervals

On the same 7,502 evenly spaced Phase 8 window starts per vintage from episodes 16, 21, 26 and 30, hard returns averaged 55.34 s with Phase 8 critics and 29.68 s with Phase 10 critics. These are frozen rescoring results. Phase 10's actual minibatch average was 19.26 s. The behavior, sampling weights and network ages differ.

We also swapped distinct hard durations symmetrically within network, episode, phase, junction and starting action wherever both times were legal on both paths. Phase 8 supported 1,145 starts and 2,811 swaps. Phase 10 supported 2,807 starts and 7,028 swaps. Mean hard and shuffled durations matched exactly at 50.88 s and 46.48 s respectively. On this edge-weighted subset the mean targets (full, shuffled, hard) were (−522.85, −474.65, −478.94) and (−313.46, −191.45, −177.26). The correction can still change numerical targets at matched durations. Windows with many partners receive more weight. These logs lack paired alternatives and cannot establish decision quality.

## Same-seed estimates and longer returns

For the primary panel we matched source and critic by seed and period. The full window spans the first free decision at or after 120 seconds. At each endpoint we add the target network's estimate for the online greedy action with discount 0.995 raised to elapsed seconds. Compulsory phases are inside intervals. Terminal states have zero bootstrap. The two soft candidates mix the full and hard targets, with 50% or 90% weight on the full return. They partially retain the mismatch correction. Neither guarantees unbiased evaluation. Deterministic recorded continuations lack support for alternative actions, so importance weighting would not recover the desired policy.

| Critics | Full weight | Hold / switch seconds | Discount hold / switch | Mass at ≥120 s | Agreement 600 / later | Spearman ρ |
|---|---:|---:|---:|---:|---:|---:|
| 8 | 100% | 124.9 / 121.0 | .535 / .545 | 100% | 49.2 / 48.3% | .048 |
| 8 | 90% | 115.2 / 114.3 | .571 / .568 | 92.2% | 40.0 / 42.5% | −.078 |
| 8 | 50% | 76.3 / 87.8 | .715 / .659 | 60.8% | 31.7 / 37.5% | −.147 |
| 8 | 0% | 27.8 / 54.6 | .895 / .773 | 21.7% | 31.7 / 35.8% | −.181 |
| 10 | 100% | 124.9 / 121.0 | .535 / .545 | 100% | 55.0 / 54.2% | .183 |
| 10 | 90% | 123.4 / 120.3 | .540 / .547 | 98.3% | 54.2 / 53.3% | .165 |
| 10 | 50% | 117.1 / 117.8 | .562 / .555 | 91.7% | 55.0 / 52.5% | .150 |
| 10 | 0% | 109.2 / 114.6 | .589 / .565 | 83.3% | 50.0 / 50.8% | .143 |

Seconds and discounts average mixture components separately. The discounted reward mass in equivalent undiscounted seconds fell from 91.98 to 33.22 with Phase 8 hard cuts and to 84.58 with Phase 10 hard cuts. Rank correlation compares signed target gaps to 600-second gaps. Mean foregone discounted reward on the selected branches rose from 4.05 to 4.78 and 3.22 to 3.35. Hard cuts actually raised switch recommendations from 33.3% to 37.5% and 35.8% to 39.2%. This does not support a universal immediate bias toward holding. Actual online choices agreed with the 600-second reference in 76/120 and 29/120 cases respectively.

### Heterogeneity and failures

| Critics | Full → hard light | Directional | Surge | Phase 0 | Phase 2 |
|---|---:|---:|---:|---:|---:|
| 8 | 67.5 → 42.5% | 40 → 37.5% | 40 → 15% | 43.4 → 30.2% | 92.9 → 42.9% |
| 10 | 65 → 52.5% | 55 → 55% | 45 → 42.5% | 51.9 → 49.1% | 78.6 → 57.1% |

Each regime has 40 interventions. Phase 2 has just 14 versus 106 in phase 0. Full → hard correct counts out of 24 by seed (11, 23, 37, 53, 71) were 11→8, 12→4, 9→6, 20→12, 7→8 for Phase 8 and 12→11, 14→12, 15→14, 15→12, 10→11 for Phase 10. Detailed strata and intervals accompany the report.

Directional trace 2007, period 250, seeds 23 and 53 is a critical exception. The original hold left 447 unfinished per run while switching cleared both. The 600-second reference still favored holding by 1.98 reward units. Both full critics favored holding. These failures remain in the data. The separate four Phase 10 validation failures were not paired interventions.

## Endpoint value diagnostic and next experiment

The full prefix rewards alone agreed with 108/120 overlapping references. Adding the endpoint bootstrap reversed 61 rankings with Phase 8 critics (55 newly wrong, six repaired) and 60 with Phase 10 (51 newly wrong, nine repaired). Agreement with the later segment went from 93 to 58 and 65. Whole-run delay agreement went from 70/118 to 51/118 and 54/118.

Mean absolute error between the bootstrap gap and the remaining discounted reference gap was 23.27 and 13.75, versus 2.64 for a zero remainder. The latter is a diagnostic only. The learned values estimate a different continuation and extend beyond 600 seconds. This comparison cannot establish miscalibration under the critics' own policies or justify dropping the bootstrap.

**Recommended next experiment** — Freeze the same networks and collect paired branches that continue under each network's own greedy policy. Evaluate predicted versus realized tail differences through clearance, including completion and matched delay. Include cases where the policy wanted to switch as well as hold and balance phases. Use fresh development demand. This would test continuation mismatch before spending another training budget. No such simulations or optimization were run here.

Reproduction commands are in README.md. Raw target and replay tables, the summary tables, checkpoint hashes and scripts are included in the archive. The final test set remained sealed.
