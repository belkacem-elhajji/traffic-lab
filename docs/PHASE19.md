# Phase 19 — Do frozen value estimates correct short-term preferences?

**At the agents' legal decision boundaries, adding the predicted future reward overturned more correct preferences than it fixed in every model family.** For balanced replay it fixed 65, spoiled 102 and strengthened 61 already-wrong preferences without flipping them. The estimates were useful for predicting the general level of congestion but poor at estimating the much smaller difference between two actions. These results concern recorded Max Pressure continuations. They do not establish the performance of a retrained controller.

## Design

We verified all 50 update-750 snapshots against saved hashes, labels and model shapes, loaded with restricted weights-only mode, and verified equality of online and target tensors after the last scheduled copy. All ten Phase 17 uniform networks were identical to Phase 15 A. Their rows are retained for reproducibility and never pooled as additional evidence. No optimizer, new simulations, test demand or training.

We reused Phase 18's 80 shared-history interventions on 20 training traces. Each intervention changed one action at age 30, then Max Pressure controlled both intersections. We checked anchor state, snapshot identifier, action, demand seed, legal decision masks, termination and agreement of reconstructed full returns with Phase 18. The primary panel has 76 completed pairs on 19 traces. Five seeds give 380 model-by-pair comparisons per family, not 380 independent experiments. This is diagnostic training traffic and some routes also occurred in replay.

We use the original negative stopped-plus-pending reward with per-second discount 0.995. Positive action gaps mean SWITCH is preferred. For each branch, sum the recorded discounted rewards up to the first free decision at or beyond 120 seconds. Call that prefix P and its duration n. At that endpoint take the online argmax over the two legal actions and query its target-network value V. The reconstructed Double DQN target is P + 0.995^n V. The observed comparison replaces V with the discounted remainder of the recorded history. Terminals have zero future value. All calculations use the original reward units. Never substitute values into a different discount.

The paired target preference uses observed prefixes on *both* branches. It is an offline learning signal. The policy's directly predicted preference at the original state comes from its two initial Q values and is reported separately. Lower delay means lower whole-run timeLoss plus departDelay per scheduled vehicle. Excess delay averages the cost of selecting the worse branch, counting zero when correct.

## Common minimum 120 seconds

The first legal endpoints occurred at 120–152 seconds (mean 129.65). Only 3 of 76 pairs had identical elapsed time in both branches. A raw prefix omits future costs and can favor shorter intervals. The comparisons below isolate what the prediction adds to the observed prefix at the same endpoint.

| Frozen model | Fixed | Spoiled | Wrong margin grew | Target correct | Direct Q correct | Target excess delay, s |
|---|---:|---:|---:|---:|---:|---:|
| 15 A / 17 uniform | 70 | 111 | 57 | 199/380 | 193/380 | 13.48 |
| 15 C | 71 | 114 | 54 | 197/380 | 193/380 | 13.57 |
| 15 D | 74 | 118 | 51 | 196/380 | 193/380 | 13.58 |
| 17 balanced | 65 | 102 | 61 | 203/380 | 187/380 | 13.22 |

The observed legal prefix alone matched lower delay 48/76 times (63.2%, 9.39 s excess). Across the five balanced seeds, adding predictions reduced this to 53.4%, with net changes of −8, −8, −8, −6 and −7 correct choices for seeds 11, 23, 37, 53 and 71. Directional accuracy fell from 67.5% to 54.0%, surge from 58.3% to 52.8%. Excess delay rose from 2.86 to 3.02 s on directional and from 16.66 to 24.56 s on surge. The prefix favored switching 265/380 times and the balanced target 202/380 times. It reduced that aggregate tendency while worsening alignment with the better individual action.

**Uncertainty.** For balanced replay, the accuracy change was −9.7 percentage points (95% interval −27.9 to +7.9), and excess delay changed by +3.83 s (−4.29 to +12.70). The point estimates favor the prefix, but these intervals include zero. We crossed five resampled seeds with whole traffic traces resampled within regime, keeping all paired branches together over 5,000 draws. Repeated seeds cannot replace additional traffic traces.

**Exactly 120 seconds.** The Phase 18 fixed-time prefix chose correctly on 41/76 (53.9%) with 19.32 s excess. Compared with that reference, the balanced target fixed 69 and spoiled 71 of 380, a −0.5 point difference (−13.7 to +12.6), while excess fell to 13.22 s. This comparison combines the extra observed seconds and the predicted value. It cannot attribute the lower cost to prediction alone.

## Predicted versus realized remainder

Endpoint means and mean absolute errors below are in reward units at the endpoint, before discounting back to the original decision. Gap error compares predicted and realized SWITCH-minus-HOLD future contributions discounted back separately by branch. A zero future difference has mean absolute gap error 3.65. This is a diagnostic reference, not a feasible claim of zero future congestion.

| Model | Predicted mean | Recorded mean | Endpoint MAE | Gap MAE | Gap sign agreement |
|---|---:|---:|---:|---:|---:|
| 15 A / 17 uniform | −487.33 | −748.52 | 289.26 | 10.16 | 57.6% |
| 15 C | −501.35 | −748.52 | 281.28 | 10.57 | 59.2% |
| 15 D | −560.04 | −748.52 | 255.90 | 11.15 | 61.1% |
| 17 balanced | −480.29 | −748.52 | 293.64 | 9.59 | 57.4% |

Balanced replay underestimated future costs by 268.22 reward units on average. It improved absolute prediction of the level over zero (MAE 748.52), yet increased gap MAE by 5.94 (95% interval +4.22 to +7.95). Its agreement with the sign of the full discounted reward fell from 265/380 to 212/380 after bootstrapping. Even substituting the exact observed tail gives only 45/76 correct delay choices, since the current discount also misaligns reward with delay.

**Example.** On surge trace 1005, J1 at second 837, switching saved 196.43 seconds per scheduled vehicle. The legal prefix favored switching by 2.14 units and the actual future contribution favored it by another 36.76. All five balanced models forecast the opposite future contribution (−8.96 to −8.04), reversing the correct decision. Both endpoint greedy actions matched Max Pressure in this example.

## Policy and horizon checks

Max Pressure supplied future traffic control. A greedy model can choose differently and its value is not a forecast explicitly trained for this continuation. Balanced endpoint choices matched pressure 53.9% of the time. Where both matched, 31 preferences were fixed and 27 spoiled (155 comparisons). Elsewhere 34 were fixed and 75 spoiled (225). Conditioning on agreement changes the population. Scoring the actual pressure action with the target network at each endpoint gave 52.4% correct, still leaving later actions and the other intersection unmatched. These data cannot isolate policy mismatch from value error.

We also reconstructed C's protected cut at the first greedy mismatch from 120 seconds up to the 240-second cap, and D's first free decision from 240 seconds. C averaged 180.16 seconds, fixed 88 and spoiled 108 (56.1% to 50.8%). D averaged 257.05 seconds, fixed 98 and spoiled 118 (55.3% to 50.0%). These are frozen reconstructions, not historical training targets. Phase 18 initial action references were Max Pressure 48/76, fixed 30 41/76, fixed 42 35/76 and actuated 36/76. None uses the two realized futures online.

## Failures and next step

Trace 1023's four incomplete pairs remain in failed.csv. No invented remainder or trip delay entered the primary analysis. Where only one branch cleared (seconds 412 and 433), all 20 distinct model/seed combinations at the common window preferred the clearing action. Neither branch cleared in the two later pairs. The original 100 histories had three incomplete runs and zero collisions or teleports.

Before a discount training experiment, isolate continuation mismatch. On a bounded subset, repeat each intervention with the corresponding frozen controller operating both signals, then compare predicted and realized tails under that controller. Keep the pressure comparison as a separate reference. If the gap remains poorly calibrated, test tail prediction and discount changes separately. Do not infer the result of training at 0.999 from these 0.995 weights.

See RESEARCH_LOG.md Phase 19 for commands. Diagnostics include per-seed, regime, phase, junction, duration equality and endpoint-match strata. Python 3.12.16, CPU PyTorch 2.9.1, 103 tests passed, all 116 original hashes verified. Frozen audit took 8.20 seconds excluding interpreter startup.
