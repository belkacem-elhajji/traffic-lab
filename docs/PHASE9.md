# Phase 9 · Do the frozen signals respond to traffic?

**Most policies were effectively timers on the sampled inputs.** Fifteen of 20 junction networks never changed their chosen action under any matched traffic edit. Thirteen always requested a switch when free and two always held on the common sample. Five networks changed some actions. Altering the downstream queue produced the most changes for the learned controllers. Reversing demand between approaches produced far more changes for pressure control.

**Replay relied heavily on exploratory trajectories.** Random intermediate actions occurred in 87.83% of newly collected windows and approximately 96.95% of the actual minibatch draws including warm-up. These observations identify a serious mismatch worth testing. They do not establish that exploration caused the rigid behavior. No weights were updated.

## Frozen behavior and controlled inputs

Every one of 74,558 logged free choices was reproduced from its Phase 8 checkpoint. The common sample contains 4,418 actual observations drawn with seed 901, one per available source policy, trace, junction, phase and green age. All ten model pairs saw the same sample at their own junction. Phase, green age and other features stayed fixed within each comparison. Only phases 0 and 2 at ages 30–59 allowed both actions. Other times are controlled by the mask and excluded. An input edit isolates a change in network output. It does not show the traffic outcome of changing a real queue.

| Matched change | State pairs | DDQN 250 | DDQN 1000 | Pressure | Fixed 30 or 42 |
|---|---:|---:|---:|---:|---:|
| Increase red queue at fixed vehicle count | 1,818 | 0.87% | 0.36% | 9.46% | 0% |
| Increase green queue at fixed vehicle count | 816 | 0.27% | 0.10% | 13.73% | 0% |
| Move heavier approach from green to red | 244 | 1.48% | 0.57% | 79.10% | 0% |
| Move three moving vehicles toward red, queues unchanged | 315 | 0.19% | 0% | 0% | 0% |
| Increase downstream congestion | 3,693 | 4.63% | 3.72% | 10.43% | 0% |

Entries are percentages of greedy decisions that flipped. Each learned column evaluates five seeds per state pair. Pressure uses the original incoming-minus-downstream rule and ties hold. It ignores moving counts. Fixed 30 switches at the first opportunity. Fixed 42 requests a switch at ages 42 and above. For ages a timer would never reach, these are rule evaluations on supplied states. Counts are descriptive, with repeated traffic traces and overlapping states.

For the approach reversal, pressure flipped toward switching in 193 of 244 cases. Among the 25 flips across both learned schedules, only five were toward switching. More halted vehicles on red produced 42 flips toward switching and 70 toward holding across 18,180 learned comparisons. The baseline is a responsiveness check, not an optimal label for every observation.

### Margins and seed variation

The margin is Q(switch) minus Q(hold), in learned reward units. Positive favors switching. A large value is a model preference, not calibrated confidence. Comparing margins between separately trained networks can conceal opposite preferences. Each cell below shows the mean signed margin and the share requesting a switch on the common real sample.

| Copy interval | Seed | J1 margin / switch rate | J2 margin / switch rate | Flips across all edits, J1 / J2 |
|---|---:|---:|---:|---:|
| 250 | 11 | +2.29 / 52.6% | +0.42 / 13.9% | 425 / 408 |
| 250 | 23 | +3.82 / 100% | +1.60 / 100% | 0 / 0 |
| 250 | 37 | +5.71 / 100% | +1.12 / 100% | 0 / 0 |
| 250 | 53 | +0.52 / 98.2% | +0.49 / 100% | 132 / 0 |
| 250 | 71 | +4.42 / 100% | +1.95 / 100% | 0 / 0 |
| 1000 | 11 | −2.76 / 0% | +1.46 / 100% | 0 / 0 |
| 1000 | 23 | +5.42 / 100% | +1.22 / 100% | 0 / 0 |
| 1000 | 37 | −4.59 / 43.0% | +1.10 / 100% | 325 / 0 |
| 1000 | 53 | −1.08 / 0% | +0.69 / 11.8% | 0 / 406 |
| 1000 | 71 | +2.31 / 100% | +1.46 / 100% | 0 / 0 |

| Regime | Real margin 250 / 1000 | Downstream flips 250 / 1000 | Pressure downstream flips |
|---|---:|---:|---:|
| Light | +0.73 / +0.32 | 2.62% / 0.36% | 8.30% |
| Directional | +2.87 / +0.45 | 6.15% / 5.02% | 7.82% |
| Surge | +3.81 / +0.28 | 4.02% / 3.92% | 13.83% |

The full cross-tabulation by seed, regime, junction and edit is in seed_by_regime.csv. In directional traffic only 36 states supported an approach reversal. Pressure flipped 34 times. The 250 and 1000 models flipped 7 and 2 times respectively across 180 model-state pairs each.

**Construction and limits.** The direction probe exchanges the count and queue bundles on equal-length external lanes of opposing phases. The moving-only probe transfers three vehicles, preserving both queues and total count. Direction denotes a local redistribution of approaching demand, not a change to the route generator. Queue probes use the low and high observed halted counts for the same lane and vehicle count with a gap of at least three. Incoming lane combinations must have appeared individually within the same regime, junction and phase. Downstream probes change the connecting-road queue from its 10th to 90th percentile with a gap of at least three and recompute all shared exit features. States must round-trip through the encoder and obey lane bounds. The combinations are plausible local inputs, not guaranteed simulator-reachable joint states. Sample sizes vary by support. Real trajectories also depend on past decisions. Their correlations alone are not the effect of traffic on the policy.

## Exploration inside the return

Reconstructed each episode's per-light randomization stream and matched every random action, action count and logged exposure total. Intermediate means strictly after the starting action and before the bootstrap. The starting action is excluded because the target evaluates that specific action. The 120-second window ends at the next free choice or earlier true completion.

| Collection episodes | Windows | With intermediate random draw | Mean intermediate choices |
|---|---:|---:|---:|
| 16–20 | 16,574 | 97.79% | 8.35 |
| 21–25 | 19,342 | 90.19% | 13.41 |
| 26–30 | 45,162 | 83.17% | 35.28 |
| All post-warm-up | 81,078 | 87.83% | 24.56 |

Even in episode 30 with ε = 0.05, 81.18% and 83.44% of windows were exposed at the two schedules. Late windows with 1–4 opportunities had 22.51% exposure, versus 93.23% with 20 or more. Among late windows starting with a greedy hold the rate was 92.17%, versus 24.07% after a greedy switch. Holding often creates more subsequent choices within the same elapsed time. Across all collection episodes 94.44% of windows had an intermediate random event at one or both lights.

A random draw can match the greedy action. For episodes 16, 21 and 26 the exact pre-rollout networks were saved. Of 15,095 windows there, 14,056 had random draws and 13,140 (87.05%) contained an actual departure from the local greedy policy. Those checkpoints each represent a different traffic regime and exploration level. For all episodes combined, 68,928 windows (85.01%) contained an action differing from the final policy on the same recorded inputs. This second measure includes policy drift. Neither statistic directly measures target bias.

**Optimizer exposure.** Replaying only the minibatch index draws from each saved random state reproduced all 20 final RNG states and buffer sizes. Of 5,760,000 sampled entries, 3,761,455 (65.30%) came from fully random warm-up and 5,584,459 (96.95%) included at least one intermediate random draw. Repeated samples and overlapping windows are not independent. The uncorrected multi-step target therefore represents returns under a mixture of behaviors, especially early in training.

### How misleading is a raw comparison?

We measured undiscounted halted plus pending vehicle-seconds over the same 120 seconds for 37,768 windows starting by second 1,380 with at least one intermediate opportunity. Comparing windows with any intermediate random draw to windows without one gave **+1,210 vehicle-seconds**. Restricting to strata with both groups and weighting by stratum size gave **−1,146**, with only 8,089 windows in common support. Strata match interval, seed, junction, episode, starting action and 300-second time bin. Most of the reversal was already present from restricting support alone (−985). Comparing just the first intermediate random branch gave −5,329 raw and +283 stratified with 34,611 windows in support.

These changes in sign are a warning about selection and confounding. Episodes, opportunity counts, initial queues, neighboring actions and future trajectories differ. A single random-branch contrast cannot identify the effect of retraining with an off-policy correction. No independent-sample significance claim is justified.

## Recommended next experiment

First compare one correction for intermediate behavior against the uncorrected 120-second target. Keep the same warm-up observations, optimizer count, exploration schedule, time discount and signal rules. A candidate is a clipped trace correction using logged action probabilities, with explicit monitoring of effective trace length. If traces collapse to one decision, it could reintroduce the old duration problem. Record per-decision behavior probabilities, both Q values, both lights' actions and all checkpoints needed to audit disagreements. Keep the minimum timer, fixed 42 and pressure comparisons. Predeclare action sensitivity, delay, completion, forced releases and worst-origin service on fresh development traces before touching final test traffic.

This phase was CPU-only and offline. No SUMO behavior, training code, weights or earlier evidence changed. The archive contains aggregate results and raw diagnostic tables. Reproduction commands are in the project README.
