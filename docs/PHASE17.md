# Phase 17 — Does congestion-balanced replay help Double DQN?

**The sampler achieved exact within-group action balance. None of the ten balanced networks learned to change actions in response to traffic on the validation runs.** Mean delay fell by 11.34 seconds per scheduled vehicle, with a paired 95% bootstrap interval from −34.91 to +5.19 seconds for balanced minus uniform. Most of the evidence is consistent with selecting different fixed timings across seeds.

## Experiment

We used Phase 15 A as the reference to isolate sampling with the original 120-second minimum return. This is a fixed-replay experiment, with no additional online interaction during fitting. Each arm started from the same untrained Phase 8 episode-15 online and target tensors and fresh Adam state. Each received the same ordered experiences from training episodes 1–16, including episode 16 before fitting. No validation experiences entered replay. Both used the same local observations, legal decisions, variable-duration Double DQN targets, per-second discount 0.995, negative stopped and pending cost, learning rate 0.0003 and target copies at 250, 500 and 750. The ten learners per arm cover seeds 11, 23, 37, 53 and 71 at J1 and J2. Each learner received 750 updates of 128 examples, or 960,000 positions per arm. All ten uniform final hashes matched archived A, including its original draw stream.

Congestion means at least ten stopped vehicles summed over the four local incoming lanes at a legal decision. For each learner, group congested starts by exact phase and age, ten-vehicle queue bins, and signed pressure advantage of switching (at least +5, at most −5, or in between). Each group offers as many pair slots as its smaller action count. Draw slots uniformly without replacement, then sample that many distinct real starts of each action in the group. Retain the uniform batch's uncongested starts except for a one-item parity adjustment, alternating the rounding direction by update index for odd counts. Check balance, count difference and no duplicate indices every batch. The replay file itself remains intact.

| Exposure across ten learners | Uniform | Balanced |
|---|---:|---:|
| Congested holds | 303,639 | 309,181 |
| Congested switches | 314,685 | 309,181 |
| Distinct congested starts drawn | 16,256 | 15,258 |
| All distinct starts drawn | 25,226 | 24,228 |

The original actions were already close to evenly split in aggregate. The intervention changes within-group proportions, group frequency, example reuse and draw order. Groups lacking one action contribute no balanced pairs. This costs 998 distinct congested starts. A group can contain different lane distributions, remote queues and future arrivals. These are observational examples, not paired rollouts from identical simulator states. Reweighting cannot supply examples missing from the buffer.

## Frozen validation

Twelve previously used validation traces 2120–2131, four per regime. We reran 60 balanced simulations and recomputed outcomes from the 60 archived A runs after verifying policy hashes, zero exploration, matched simulator settings and demand. The 48 baseline records are reused from the same grid. No final test access. Every run cleared, with zero recorded collisions or teleports. All 62 new simulator logs including parity were clean. Parity matched 322 trips and 3,198 signal samples.

Mean SUMO timeLoss plus departDelay in seconds per scheduled vehicle through clearance. Equal weight per seed and trace. Negative differences favor balancing.

| Controller | Light | Directional | Surge |
|---|---:|---:|---:|
| Uniform A | 37.29 | 710.38 | 1081.44 |
| Balanced A | 37.26 | 691.92 | 1065.92 |
| Fixed 30 | 31.18 | 703.27 | 1068.42 |
| Fixed 42 (native) | 35.36 | 731.36 | 1016.93 |
| Actuated | 36.08 | 581.93 | 1014.60 |
| Max pressure | 31.37 | 461.87 | 1112.12 |

| Paired effect | Mean | 95% interval |
|---|---:|---:|
| Light delay, s | −0.03 | −5.37 to +5.91 |
| Directional delay, s | −18.46 | −47.88 to 0.00 |
| Surge delay, s | −15.52 | −55.19 to +16.70 |
| All delay, s | −11.34 | −34.91 to +5.19 |
| Mean of run p95 delays, s | −13.72 | −51.22 to +12.78 |
| Worst origin mean delay, s | −6.92 | −55.88 to +32.46 |
| Mean stopped time, s | −5.67 | −19.44 to +3.18 |
| Network queue p95, vehicles | −1.15 | −6.47 to +3.35 |
| Completion by horizon, percentage points | +0.26 | −0.24 to +0.86 |

Intervals use 5,000 crossed resamples of seeds and traces within regime, keeping arms paired. Only five seeds and four traces per regime limit precision. Surge worst-origin mean delay rose from 1648.83 to 1665.03 s despite lower average delay. See service.csv, effects.csv and baselines.csv for the full metrics.

## What changed

| Seed | Delay difference, s | Identical queue histories out of 12 |
|---|---:|---:|
| 11 | +5.26 | 11 |
| 23 | −4.31 | 0 |
| 37 | 0 | 12 |
| 53 | −57.62 | 0 |
| 71 | 0 | 12 |

Seed 53 changed J1 from holding until the cap to switching at the first opportunity. Its J2 already switched immediately. Without seed 53 the remaining average difference is approximately +0.24 seconds. This is a sensitivity check only. The primary estimate includes all five seeds.

Seven balanced networks always switched at legal choices and three always held. The original had nine constant networks and one with some variation. Holding phase and age fixed, 34,430 traffic edits per arm produced zero action flips after balancing versus three for uniform. Predicted action margins moved without changing the chosen action. This pilot offers no evidence of improved traffic adaptation, and cannot rule out other replay designs or longer training.

## Next experiment

Keep the uniform reference. First collect actual matched hold and switch branches from congested **training** states under a common continuation and compare the reward gap with the eventual delay gap. Check whether matched examples cover the sparse neighborhoods identified in Phase 16. Test a discount change separately. Do not scale training based on this mean alone.

## Reproduction

See RESEARCH_LOG.md Phase 17. Python 3.12.16, CPU PyTorch 2.9.1, SUMO 1.22.0. Training and evidence writing took 56.67 s combined, validation and parity 59.20 s wall time. All 95 tests passed and 116 original file hashes matched. The data archive includes scripts, summaries and loss records. Local prior runs, simulator inputs and checkpoints are required to rerun. The 140 new checkpoints and exact draw tensors remain in the project run directory.
