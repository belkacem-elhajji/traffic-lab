# Phase 20 — Can frozen agents predict their own traffic outcomes?

**Changing who controls the lights changes which action helps. It does not resolve the prediction problem.** In 378 comparable balanced-replay decisions across five seeds, the lower-delay choice reversed in 47.1% when the agents replaced Max Pressure after the intervention. Their mean absolute error in the discounted future difference between SWITCH and HOLD moved from 9.62 to 9.59 reward units. The paired change was −0.02 (95% interval −3.09 to +3.16). There is no clear improvement in this comparison.

## What the models predicted under their own policies

Each row has 388 complete seed-by-state comparisons from 400 planned. Positive reward is better. More negative values indicate larger costs. The forecast and observed columns average the remaining discounted reward at each endpoint across both branches. The final two columns compare mean absolute errors of action differences back at intervention time. Smaller errors are better.

| Checkpoint | Forecast | Observed | Endpoint MAE | Future gap MAE | Zero-gap MAE |
|---|---:|---:|---:|---:|---:|
| 15 A / 17 uniform | −495.53 | −778.20 | 297.94 | 12.50 | 5.37 |
| 15 C | −509.27 | −778.20 | 288.13 | 12.72 | 5.40 |
| 15 D | −577.52 | −784.04 | 253.02 | 21.06 | 7.00 |
| 17 balanced | −479.40 | −773.28 | 306.17 | 9.84 | 4.93 |

The balanced models underestimated future costs by 293.88 units on average. They got the direction of the future difference right 64.9% of the time, yet predicting zero difference gave less absolute error. The excess error was +4.91 units (95% interval +2.98 to +7.41). Correct signs alone do not ensure good magnitudes. Arm D had the smallest endpoint error and largest action-gap error. Each arm generated its own outcomes, so these rows describe different continuations.

## Did the estimate improve the choice?

| Checkpoint | Prefix alone | Prefix + forecast | Fixed | Spoiled | Wrong margin grew | Direct initial Q |
|---|---:|---:|---:|---:|---:|---:|
| 15 A / 17 uniform | 47.4% | 48.7% | 106 | 101 | 74 | 51.0% |
| 15 C | 48.5% | 47.7% | 102 | 105 | 75 | 52.1% |
| 15 D | 50.8% | 44.6% | 105 | 129 | 70 | 49.2% |
| 17 balanced | 46.6% | 47.7% | 95 | 91 | 82 | 53.9% |

For balanced replay, the forecast contributed four net correct choices (181 to 185 of 388). The accuracy change was +1.0 percentage point (95% interval −13.4 to +13.6). Mean excess delay moved from 10.40 to 10.54 seconds per scheduled vehicle, a change of +0.14 (−3.63 to +4.94). The models did not consistently correct or amplify errors. Directional decisions lost five correct choices and surge gained nine. Net changes by seed 11, 23, 37, 53 and 71 were −9, +7, +10, −8 and +4. Excluding simultaneous free choices gave 45.1% to 47.4% on 293 comparisons.

Balanced replay's prefix favored switching 93.0% of the time, while the combined target favored it 46.6% and switching actually helped in 43.8%. Fixing the aggregate switch rate did not identify which specific approaches needed green. The exact 120-second prefix achieved 54.4%. The minimum legal window averaged 129.64 seconds and can end at different times in each branch. Even the full realized discounted return preferred lower delay just 63.9% of the time. This leaves both estimation error and objective alignment to investigate.

On these same balanced-model branches the direct Q choice achieved 53.9% accuracy with 9.90 s excess delay. The initial Max Pressure choice achieved 54.1% (9.15 s), actuated 57.5% (9.14 s), fixed 30 achieved 43.8% (10.72 s), and fixed 42 achieved 56.2% (9.28 s). These figures evaluate only the initial action under a common subsequent policy.

### Longer windows

C under its own protected rule reached a mean 258.92 s, with accuracy rising from 53.6% to 58.8% (102 fixed, 82 spoiled). Excess delay fell by 3.08 s (95% interval −7.52 to +0.26). D reached 257.06 s, moving from 55.9% to 57.2% (101 fixed, 96 spoiled). Both still had greater gap error than the zero-gap reference. These results warrant a matched horizon study and do not establish controller superiority.

## Same anchors as Phase 19

Below, pressure and own columns refer to the continuation, with 378 complete comparisons per row. The initial Q error uses the identical anchor inputs and scalar predictions in each comparison. The future gap uses the endpoint reached in that branch.

| Model | Initial Q MAE, pressure → own | Future gap MAE, pressure → own | Lower-delay choice reversed |
|---|---:|---:|---:|
| 15 A / 17 uniform | 243.79 → 248.31 | 10.19 → 12.30 | 45.8% |
| 15 C | 238.05 → 241.69 | 10.60 → 12.51 | 46.8% |
| 15 D | 218.50 → 220.04 | 11.18 → 20.88 | 47.4% |
| 17 balanced | 246.36 → 249.17 | 9.62 → 9.59 | 47.1% |

Balanced initial Q MAE changed by +2.81 (−4.10 to +9.86). Its endpoint MAE rose from 294.47 to 309.49, a change of +15.02 (+3.44 to +26.40). The lower-delay reversal rate had interval 39.5% to 54.6%. Continuation affects both state visitation and outcomes. This comparison cannot isolate a single cause of the value errors.

**Revisit trace 1005, J1, second 837.** Switching saved 196.43 s per vehicle under pressure in Phase 19. Under balanced seeds 11 and 53 it still saved 124.53 s, yet their negative predicted future differences overturned a correct prefix. Under seeds 23, 37 and 71, switching instead added 37.67 s. Those models reinforced an incorrect prefix. The same starting observation had different consequences under different future control.

## Completion, checks and recommendation

The pilot ran 685 distinct simulator histories in 797.56 s, with 663 complete and 22 timeouts. Zero collisions, teleports or log warnings were observed. On directional trace 1013 at J2 second 882, two distinct HOLD trajectories left 535 vehicles unfinished. All SWITCH trajectories cleared. For the two affected balanced seeds, both the initial Q and combined target favored clearance. On surge trace 1023 the two earlier interventions cleared both ways under all frozen models. The two later interventions left 1,207 vehicles unfinished for every policy and both actions, producing 20 distinct timeouts. No timeout received a fabricated final reward.

**Next experiment.** Before fitting, rescore the saved own-policy histories at fixed common times and legal decision times, keeping the discount constant first. Then vary discount on the same recorded costs. Compare delay alignment, failure sensitivity and the magnitude of the future difference required to correct each prefix. Do not reuse .995 forecasts as estimates of a different reward or discount. The current evidence does not justify simply extending training.

Python 3.12.16, CPU PyTorch 2.9.1, SUMO 1.22.0. All 110 tests passed. Original 116 file hashes and simulator parity were verified. An initial report attempt stopped on batch versus single-state float32 rounding. Across 5,600 value records the maximum difference was 0.00018311 and no greedy choice changed. The corrected report uses a shared scalar prediction per action after checking all decisions. The viewer shows archived Phase 19 values rounded to two decimals. No model was trained. See RESEARCH_LOG.md Phase 20 for commands.

## How to read the comparison

We tested the same 80 congestion decisions used in Phase 18, drawn from ten directional and ten surge training traces. Each decision occurred at age 30 with at least ten stopped incoming vehicles. This is a diagnostic on development traffic. Some routes also contributed to training. The final test split stayed sealed.

### One intervention, then both lights follow the frozen agents

We loaded the 50 update-750 snapshots from Phases 15 and 17 with restricted weights-only loading. Architecture, hashes, labels and equality of online and target tensors were checked. Each policy pairs J1 and J2 from the same arm and seed. All ten Phase 17 uniform networks duplicate Phase 15 A exactly. Their results are kept in the files and counted once in cross-model descriptions.

For each branch SUMO replayed the same demand and seed with Max Pressure up to the Phase 18 decision. We checked the saved SUMO XML snapshot hash, legal local state and index, config, inputs and signal and queue histories through the intervention against the corresponding old branch. At the intervention the selected light took HOLD or SWITCH. The other light retained its simultaneous Phase 18 action, so this is a one-action experiment. At 20 of the 80 states the second light had a free choice that second. The simultaneous strata in the tables flag these states. From the next simulated second onward, both lights used their own frozen greedy policy at every free decision. Yellow, minimum and maximum greens remained enforced. Exploration was zero.

A deterministic trajectory can serve more than one checkpoint pair when every action on the path is identical. After running a representative we checked each candidate network on the entire sequence of free states at both lights. Close output margins were recalculated with single-state inference. Any disagreement required a separate trajectory or a match to another representative. A separate audit checked every assignment again against recorded states and applied actions. Network-specific values were always computed separately. Reuse does not increase the number of independent observations.

### Two distinct predictions

1. **At the initial state**, each model predicts Q(HOLD) and Q(SWITCH). Compare these to the two observed full discounted returns. This is the cleanest comparison with Phase 19 because both predictions start from the same inputs and the same weights. Direct Q accuracy refers to the greedy choice here.
2. **At the end of the short window**, compare the frozen prediction V with the discounted return observed from that endpoint onward. The online network chooses the action, the target network values it, and we verify that the policy actually took it. This endpoint can change when the continuation changes. Differences from Phase 19 therefore reflect both the policy and the states it visits.

All values use the original per-second discount 0.995 and negative stopped-plus-pending count divided by 100. We independently recomputed completed returns from trips and queues. There is no fitting. A terminal has zero future return. A timeout is censored. Unfinished runs remain in service and failure records and are excluded from paired final outcomes.

For the common diagnostic, n is the elapsed time to the first free decision at or beyond 120 seconds. P is the observed discounted reward up to n. The reconstructed target is P + 0.995^n V. The realized return substitutes the observed remainder for V. Each branch uses its own n. The difference between SWITCH and HOLD is positive when the reward favors switching. The **future gap error** is the absolute error of the predicted difference between the two discounted future contributions. The zero-gap reference assumes no difference between the future contributions. Endpoint prediction errors are measured in reward units at the endpoint, before discounting back. Raw initial Q, reconstructed target and full observed reward are separate quantities. The reconstructed target uses both recorded prefixes and cannot be deployed as a live decision rule.

The primary comparison uses a common 120-second minimum across model families. The extra C and D rows follow the native longer window. C cuts on a non-greedy action only beyond its protected floor. All subsequent actions here are greedy, so C reaches its 240-second cap like D, with possible overshoot until the next free decision.

### Delay and uncertainty

The lower-delay branch has smaller mean SUMO timeLoss plus departDelay per scheduled vehicle through clearance. Excess delay is zero for a correct choice and the absolute delay difference for an incorrect one. Tied predictions split credit. Tied outcomes supply no preferred action. A correction changes a wrong prefix preference to a correct one. A spoiled preference is the reverse. Amplification keeps the wrong preference and increases its margin.

We compare the same frozen model, seed, trace, junction, phase and action against the prior pressure continuation. Matched comparisons use only pairs that finished both ways under both continuation rules. The preferred action itself can change with the continuation. We also evaluate fixed 30, fixed 42, actuated and Max Pressure as initial choices followed by the same frozen controller. These are decision references, not full-controller performance estimates. Service summaries retain delay, p95 delay, stopped time, worst origin, completion by horizon, unfinished trips, queue tails, phase durations, collisions and teleports.

Intervals are exploratory 95% percentiles from 5,000 crossed resamples of the five seeds and whole traces within demand regime. Each resample preserves paired decisions, weights available pairs, and counts only draws with observations. Incomplete histories, repeated deterministic behaviors and the small number of traffic traces limit inference. The same observations are reused across models, outcomes and diagnostics.

## Evidence map

- histories.csv contains one row per physical rollout. branches.csv maps every frozen policy and window to the trajectory it used and records forecast and observed returns.
- pairs.csv and summary.csv compare HOLD versus SWITCH. The mode value 120 means the common legal window. The letters C and D identify the longer sensitivity checks. failed.csv is emitted if any pair was censored.
- matched.csv and comparison.csv compare to Phase 19 on common completed pairs. Columns starting with old_ refer to Max Pressure continuation. Changes are own minus pressure, so negative error changes favor own continuation.
- intervals.csv contains the clustered intervals. service.csv separates the initial action and demand regime. Raw SUMO histories, per-run decisions and trajectory assignments remain in the project run folders.
