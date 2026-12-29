# Phase 22 — Readiness of the original training replay

**Do not use the archived replay alone to judge the 1,800-second objective.** It supports the arithmetic, but most starts end at clearance and the long returns are dominated by exploratory actions. This is a fixed-data diagnosis. No fitting, simulation, model changes or final test access.

## What was checked

We reconstructed the Phase 15 A replay and verified each initial checkpoint, trajectory, training demand hash, initial action sequence, decision duration, discounted original cost and sample identity. The two signals share a network reward. Episodes 1–15 come from the Phase 6 warm-up, and episode 16 matches the common Phase 8/10 trajectory. We used the original five seeds (11, 23, 37, 53, 71), two lights, 16 training traces per seed, 80 complete histories and 25,226 distinct starts. The actual 750 batches of 128 per learner contain 960,000 positions. Repeated draws are not independent evidence. Original file verification covered 116 hashes.

The current network accepts only legal two-action decisions. Accumulate until the first such endpoint at or after the minimum duration or until true clearance. Check the actual clock, terminal markers, adjacent states, legal decisions and last elapsed second. A true terminal always gets zero bootstrap, including when exactly at the floor. A timeout is not terminal. This historical panel has no timeouts. Future censored suffixes without a valid endpoint must be separated. Never cross an episode reset.

## Coverage

| Regime | Starts | Reach 1,800 s | Nonterminal at endpoint | Disjoint full stretches |
|---|---:|---:|---:|---:|
| Light | 5,410 | 0 | 0 | 0 |
| Directional | 9,115 | 3,851 | 3,804 | 25 |
| Surge | 10,701 | 5,548 | 5,499 | 42 |
| Total | 25,226 | 9,399 | 9,303 | 67 |

37.3% reach the duration. Another 15,827 clear earlier, and 96 full windows also end at clearance. The 15,923 terminal starts remain valid and should be retained. By comparison, the 120-second reference has 23,920 nonterminal starts. Only 353,738 of 960,000 actual draws would bootstrap at the long horizon. The ten individual learners have 890–977 full starts each. None has 2,048 full starts, though the existing warm-up threshold applies to total buffer size. Do not silently drop shorter terminal returns to manufacture a constant duration.

The maximum count of non-overlapping full intervals is 67 when combining lights within each history. Each individual light also yields 67 over all histories. This is a temporal coverage statistic, not an effective sample size. Different seeds share demand, and adjacent windows can share most of their costs.

## Intermediate actions

We reproduced exploration flags from the original random streams and verified the recorded counts. The first 15 episodes use epsilon 1 and episode 16 uses 0.8. Exploration can still happen to choose the greedy action. We compared recorded actions to the greedy decisions of the initial network and the frozen update-750 uniform and balanced models on those recorded states. Count only free actions strictly inside the window, excluding the initial and endpoint seconds. The other light's simultaneous initial choice is excluded too.

Each full long window contains an average 105.0 subsequent choices at its own signal and 105.9 at the other. The recorded sequence differed on average at 107.0 of those choices from initialization, 106.3 from uniform and 106.1 from balanced. None of the 9,399 full windows matched any of the three references throughout, even at the originating light alone.

| Reference | Median to first own disagreement | Mean | Disagreed before 120 s |
|---|---:|---:|---:|
| Initial | 33 s | 29.45 s | 9,144 of 9,399 |
| Uniform | 33 s | 40.42 s | 8,799 of 9,399 |
| Balanced | 33 s | 40.41 s | 8,804 of 9,399 |

An immediate greedy trace cut would shorten most returns drastically. A protected long window still attributes many intervening decisions to the first action. These comparisons describe replay overlap at fixed states. They cannot recover what would have happened after changing an action. They do not prove learning is impossible.

## Reward scale

The table weights each start by its actual Phase 15 draw frequency. All costs use the existing divisor of 100. Values are absolute observed prefixes before bootstrapping. We did not combine old Q values with new rewards.

| Signal | Mean | RMS | 95th percentile | Max | Average bootstrap coefficient |
|---|---:|---:|---:|---:|---:|
| Stopped + pending, .995, 120 s | 223.66 | 332.08 | 763.33 | 882.57 | .480 |
| Outstanding, .9995, 1,800 s | 2,659.18 | 3,854.82 | 8,345.16 | 9,533.11 | .149 |
| Outstanding, 1, 1,800 s | 3,813.40 | 5,671.67 | 12,385.94 | 14,102.04 | .368 |

The discounted candidate's mean magnitude is 11.89 times the old mean here. Phase 21's roughly 26 times was measured on selected congested interventions under different policies. Use the actual training distribution to calibrate. To match original prefix RMS on this replay, divide the new per-second rewards by a further 11.6082 and 17.0793 respectively. These are starting scale controls, not validated hyperparameters. Use one fixed positive divisor per arm across both lights and all regimes. Recompute from training-only data if the collection policy changes. Monitor target scale, absolute TD error, Huber saturation and clipping. Do not scale one part of a return without scaling its corresponding value estimate.

## Proposed next experiment, subject to approval

1. First collect a bounded training-only panel of matched HOLD and SWITCH branches from the same congested states. Use a fixed jointly greedy continuation at both lights after the intervention. Record every free action, behavior probabilities if randomized, true clearance, timeouts and phase clocks. Use separate traces for later validation. Keep Phase 20's diagnostic interventions out of fitting. Check the fraction of independent histories, legal support, replay reuse and mismatch as the candidate policy evolves. If coverage stays sparse, keep this a frozen policy evaluation study.
2. Keep the original replay for a separate historical control. On the new shared trajectories compare original .995 stopped plus pending at 120 s, a horizon-only control at 1,800 s, outstanding .995 at 1,800 s, and outstanding .9995 and 1 at 1,800 s. Keep exact 1,800 s as a scoring reference. Freeze training-only scale factors before fitting. Treat changes in scale as part of the treatment and include a raw-scale sensitivity check before attributing gains to the discount.
3. For an approved bounded pilot, use the same untrained initial tensors, empty Adam state, matched starts and draws, batch 128, seeds 11/23/37/53/71, both lights, 750 updates and copies at 250/500/750. Do a short timing and stability check before committing to the full budget. Log realized horizons, target and gradient distributions, action margins and traffic responsiveness. Reassess divergence from the collection policy at each checkpoint. A frozen continuation at collection is not guaranteed to match a later learned policy.
4. Evaluate frozen policies with zero exploration against fixed 30/42, actuated and Max Pressure with identical development demand. Retain all failures, report paired timeLoss plus departDelay, p95, stopped time, queue tails, completion, worst approach and safety. Preserve final test demand until the research protocol is locked.

See RESEARCH_LOG.md Phase 22 for commands. Python 3.12.16 and CPU PyTorch 2.9.1. All 122 tests passed. The main reconstruction took 20.88 seconds. Detailed per-start, per-history, overlap and scaling tables are saved with the audit.
