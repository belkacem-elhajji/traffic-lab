# Phase 7 · Why the agents hold green

**The frozen agents underestimate future queue costs. Unequal action durations magnify the error.** On 80 selected heavy-traffic holds, the current one-decision Double DQN target favored holding every time. A single legal switch improved measured discounted queue reward over the next 120 seconds in 77 cases and over 600 seconds in 76. The timing formula passed exact checks. The evidence supports testing longer return windows before changing the reward or network. No policy was trained, selected for deployment or tested on final demand.

## The controlled intervention

For each of 120 saved Phase 6 validation runs, replay the identical seed, demand, network, controller clock and frozen episode-30 policy. From second 375 to 1299 inclusive, take the first greedy hold with red approaches totaling at least five more halted vehicles than green and green age 30–58. Break simultaneous ties in favor of J1. Change just that action to switch. Both models then act greedily on the states they encounter. All 120 runs qualified, 79 at J1 and 41 at J2. The selected times ranged from 375 to 476.

The replay matched signal and queue logs up to each intervention, the exact 15-feature decision state, input hashes, simulator settings and online weights. The original hold lasted one second to the next free choice. The switch lasted 33 seconds including three yellow and 30 mandatory green. We excluded age 59 because holding there commits to 34 seconds including the forced release. Findings apply to the selected states. They cannot explain every late hold.

| Demand | Pairs | Frozen target favors switch | Switch improves 33 s reward | 120 s | 600 s | Lower trip delay among complete pairs |
|---|---:|---:|---:|---:|---:|---:|
| Light | 40 | 4 | 34 | 24 | 21 | 17/40 |
| Directional | 40 | 0 | 40 | 40 | 38 | 28/38 |
| Surge | 40 | 0 | 38 | 37 | 38 | 22/40 |

A positive reward difference means lower discounted cost. Scores use the actual global reward, minus halted and pending vehicles divided by 100 each second with discount 0.995. Elapsed windows start at the choice. Empty time after completion has zero cost. All windows end before the common 6,000-second cap. There were no detected collisions or teleports. The two original failures remain in the comparison. On directional trace 2007, seeds 23 and 53 with the 250-update schedule both left 447 vehicles unfinished. Switching J1 at second 378 cleared both runs. These are two models on the same demand, not independent traffic replications.

**Reward and trip delay can disagree.** Directional switches improved all 40 short-window rewards but only 28 of 38 comparable full-trip delay outcomes. Surge mean delay changed by −168.61 s, with a wide exploratory interval from −335.58 to +9.02 s. Light traffic changed by +0.22 s (−1.09 to +1.22). Directional delay has no group score because of the two incomplete originals. No blanket switching rule follows from these selected interventions.

## Test 1 · Does the formula inherently penalize switching?

The production target adds the discounted reward up to the next choice to the target network's continuation discounted by 0.995 raised to the seconds elapsed. The online network selects the next action. With ten vehicles waiting and constant cost for 60 seconds, the true value is identical under either action. Giving both choices zero continuation at age 30 produces a spurious switch disadvantage of 2.949 reward units. Supplying the exact remaining cost removes it. At age 59 the zero-continuation error reverses sign because the forced hold is longer.

In a second deterministic queue, switching starts three seconds of clearance and then serves one vehicle per second. Holding delays that sequence by one second. The switch-minus-hold target at age 30 moves from −0.636 with zero continuation to −0.270 with half the true continuation and +0.096 with the exact continuation. The last result equals direct 60-second scoring. No extra division by interval length is needed to recover the intended discounted objective.

## Test 2 · Where the frozen estimate goes wrong

All entries are means in discounted reward units, switch minus hold. The next-choice target equals the first two columns added together. The 600-second outcome replaces the estimated continuation with the realized continuation for each branch. The frozen target is reconstructed at evaluation time, not an archived optimizer label.

| Demand | Reward to next choice | Estimated continuation difference | Current target gap | Realized continuation difference through 600 s | Measured 600 s gap |
|---|---:|---:|---:|---:|---:|
| Light | −1.94 | +0.43 | −1.51 | +2.05 | +0.11 |
| Directional | −29.62 | −0.05 | −29.67 | +41.78 | +12.16 |
| Surge | −10.10 | −5.27 | −15.36 | +16.49 | +6.39 |

On directional demand the estimated future cost after holding was only 9.29 units versus 270.93 observed through 600 seconds. After switching it was 9.34 versus 229.15. The target largely misses the cost of the queue that remains after the one-second hold. The 600-second return is a finite realized path, not an exact expected value. In both heavy regimes each update schedule independently favored holding in all 20 target comparisons.

At 120 seconds, the mean directional advantage of +5.58 came from +3.46 local queue reward, −1.50 at the other junction and +3.62 from fewer vehicles pending entry. For surge, the corresponding values were +1.84, +0.95 and −0.28. The total surge advantage was +2.51. Removing discounting from the 120-second scoring still favored switching in 37/40 cases in each heavy regime. Pending entry and the other junction affect the global reward but are only partially visible to each local network.

The final replay buffers also contain 169,420 nonterminal ordinary holds, 43,960 switches and just 1,794 age-59 holds. These pooled counts include the shared warm-up in both schedules. On age-59 hold states every agent still assigned a higher mean value to hold, even though its duration advantage had disappeared. Limited late-state coverage and generalization are additional hypotheses. The evidence cannot isolate their effects without a separate experiment.

## Test 3 · Recalculate targets over longer windows

For each branch, collect actual discounted rewards to its first free decision at or beyond the specified time, then bootstrap with the same frozen networks. This respects clearance and can overshoot the threshold. Compare the sign of that gap against the sign of the fixed 600-second outcome.

| Minimum elapsed time | Light agreement | Directional agreement | Surge agreement |
|---|---:|---:|---:|
| Next choice | 19/40 | 2/40 | 2/40 |
| 33 s | 23/40 | 38/40 | 38/40 |
| 60 s | 28/40 | 38/40 | 32/40 |
| 120 s | 32/40 | 38/40 | 36/40 |
| 240 s | 37/40 | 38/40 | 37/40 |

These windows overlap the outcome used for comparison. Longer windows mechanically use more of the observed future. The result is a sensitivity diagnostic, not independent prediction accuracy. The four traces per regime, five training seeds and two copy schedules are paired. Intervals in summary.csv use 5,000 crossed bootstrap samples of seeds and traces with the two schedules averaged inside each cell. The 120-second reward advantage was +5.58 [4.28, 6.63] directional, +2.51 [0.94, 3.81] surge and +0.13 [−0.42, 0.61] light. Repeated validation use limits generalization.

## Recommendation

Keep the existing per-second cost and legal signal rules. In a separately authorized experiment, compare the current target to a multi-step return over a minimum elapsed window such as 120 seconds. First specify how to handle exploration in intermediate actions, terminal states and censored tails. Match optimizer updates, seeds, initial replay, target-copy interval and traffic. Track forced releases separately at age 59, unfinished trips, origin fairness and actual trip delay. Use new development traces for confirmation and leave final test traffic sealed.

## Reproduction

See README.md for commands. CPU only, Python 3.12.16, SUMO 1.22.0, PyTorch 2.9.1+cpu. The branch replay took 129.55 seconds with five workers including parity, excluding offline analysis. The companion archive contains per-pair results, timing checks, training-buffer counts, longer-window diagnostics, summaries and the experiment design. The existing weights and earlier evidence were unchanged.
