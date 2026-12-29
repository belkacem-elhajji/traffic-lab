# Phase 13 · When does the controller start favoring hold?

**The first large split is visible after 150 updates, before either target copy and before replay composition diverges.** Phase 10 holds at every observed non-exploratory first opportunity in episode 17. Phase 8 holds at 39.4%. The strongest explanation for the early split is the interaction of greedy trace cuts, unequal action durations and initially near-zero continuation estimates. Later replay is increasingly hold-heavy and may reinforce it. The current reward also disagrees with trip delay in some states. These are separate findings.

## Timeline

At age 30, the first free decision after compulsory green, the two actions are hold for one second or switch and wait 33 seconds to the next free choice. Each training rollout happened before its 150 optimization updates. Replaying the saved exploration streams separates random draws from greedy choices, even when both choose the same action.

| Training episode | Prior updates | Phase 8 greedy holds at age 30 | Phase 10 greedy holds at age 30 | Phase 8 / 10 replay holds after rollout |
|---|---:|---:|---:|---:|
| 16 | 0 | 47/95 | 47/95 | 49.2 / 49.2% |
| 17 | 150 | 97/246 | 241/241 | 49.2 / 50.3% |
| 20 | 600 | 300/843 | 777/798 | 49.9 / 54.3% |
| 30 | 2,100 | 636/1,823 | 1,332/1,419 | 59.2 / 79.1% |

Episodes 16 and 17 show one schedule since both copy schedules are identical then. Later rows pool both schedules. Decision counts depend on the policies. Different traffic and exploration across episodes preclude treating these rates as a fixed-state learning curve. The split is bracketed within updates 1–150 on the observed traffic. There is no saved weight snapshot inside that block. Episode 17 is directional traffic. Some preference already exists by chance at initialization, with very small margins.

### Fixed-state check

For each seed and copy period, both policies were scored on the same recorded inputs from both Phase 12 policy families. Each checkpoint column includes 240 observations across 12 traces, all at age 30. These include repeated states and are not 240 independent observations. Values are averaged in discounted training reward units. Switch advantage is Q(switch) minus Q(hold). Negative favors holding.

| Model | Episode | Updates | Q hold | Q switch | Switch advantage [95% interval] | Holds |
|---|---:|---:|---:|---:|---:|---:|
| Shared | 15 | 0 | 0.02 | −0.00 | −0.02 [−0.06, 0.01] | 143/240 |
| Phase 8 | 20 | 750 | −277.45 | −274.75 | +2.70 [−1.60, 6.45] | 73/240 |
| Phase 8 | 25 | 1,500 | −409.97 | −408.26 | +1.71 [−0.58, 4.25] | 98/240 |
| Phase 8 | 30 | 2,250 | −458.20 | −453.75 | +4.45 [1.88, 6.90] | 44/240 |
| Phase 10 | 20 | 750 | −7.34 | −78.26 | −70.92 [−86.80, −56.57] | 227/240 |
| Phase 10 | 25 | 1,500 | −18.79 | −88.86 | −70.07 [−86.00, −54.78] | 237/240 |
| Phase 10 | 30 | 2,250 | −50.90 | −100.70 | −49.80 [−61.82, −38.04] | 229/240 |

At episode 20 every Phase 10 seed and schedule had a negative mean gap, ranging from −78.93 to −65.96. In the 1,000-update arm, the target network was still at initialization while the online gap reached −72.94. Phase 10 held in all 160 directional and surge states at episodes 20 and 30. The episode-20 gaps were −2.12 in light traffic, −68.06 in directional and −142.57 in surge. The preference weakened in magnitude by episode 30 but remained common. The endpoint comparison differs from Phase 12's 120 own-policy inputs per model because both versions now see both banks. Earlier checkpoints are evaluated for drift only. Their own continuations were not simulated.

## Replay audit

The episode-15 weights, replay order, training episode 16 intervals, nominal windows, sample streams and update counts match across the two methods. Both used the same reward, architecture, optimizer and target schedule within each comparison. The first block drew 96.2% of its samples from random warm-up, with 49.2% holds. The difference in the return rule is present before any difference in replay data. This supports a causal role for that rule in the early divergence within the matched pilot. The specific mechanisms below have not been independently randomized.

Reconstructing 11,520,000 draws reproduced the stored replay and final random-generator state at all 120 post-warm-up junction checkpoints. The phase-wide warm-up counts matched earlier audits exactly. Mean hold frequency of draws stayed within 0.17 percentage points of mean buffer frequency for each episode and version. There is no evidence that the uniform sampler disproportionately selected holds. Uniform sampling still weights each free decision equally. A long hold can produce many successive entries, while switching suppresses further decisions for 33 seconds.

By episode 30, holds accounted for 97.3% of new Phase 10 entries on average across agents, 79.1% of its buffer and 79.1% of draws. At age 30 alone the mean share was 61.8% of draws at that age versus 43.3% for Phase 8. This later imbalance could reinforce a poor policy. It cannot explain the initial split. The shared warm-up distribution may amplify the effect of the correction even when action counts are balanced.

### What changes in the first minibatch?

We reconstructed the first 128 sampled entries per seed and junction, counted once across the duplicated schedules and versions. All 1,280 draw positions and estimator results matched across copies. We computed both candidate targets using the same initial online and target networks. These are different states across actions. The next check controls for that.

| Initial draw action | Draws | Phase 8 seconds | Phase 10 seconds | Phase 8 target | Phase 10 target |
|---|---:|---:|---:|---:|---:|
| Hold | 616 | 131.71 | 14.06 | −227.33 | −21.11 |
| Switch | 664 | 131.70 | 45.60 | −235.71 | −93.62 |

At age 30 alone, the cut horizon averaged 14.34 versus 46.38 seconds. Phase 10 ends the return before the first intermediate action that disagrees with online greedy behavior. Early cuts expose a short hold to fewer negative reward seconds than a switch. Initial value estimates contribute almost nothing for the omitted future. With smooth L1 loss the mean clipped target-minus-prediction residual was −0.74 for holds and −0.96 for switches under cuts, versus −0.97 and −0.98 for full returns. A target gap is not a parameter update. These scalar residuals exclude shared network gradients and Adam dynamics.

### Same starting state, both actions

We applied the initial networks to both recorded Phase 12 branches. This is a fixed-trajectory diagnostic. Later actions follow the saved final policy of the source branch. They are neither initial-policy continuations nor the actual first minibatch.

| Source of 120 paired states | One decision gap | Hard cut gap | Full gap | Cut minus full [95% interval] |
|---|---:|---:|---:|---:|
| Phase 8 | −42.62 | −30.57 | +2.03 | −32.60 [−58.22, −14.09] |
| Phase 10 | −47.97 | −20.57 | +7.96 | −28.53 [−61.57, −4.85] |

The one-decision estimate favored hold on all 240 pairs. Hard cuts favored it on 150, full windows on 39. With a synthetic cost of one per second regardless of action and zero continuation value, the 1-versus-33-second gap is −29.49 at discount 0.995. An exact constant-cost continuation of −200 cancels this gap. This demonstrates the duration mechanism even without traffic-dependent rewards. It does not prove that replacing the continuation estimator would eliminate learned bias.

## Reward alignment

We reconstructed all 480 Phase 12 reward histories from halted vehicles, scheduled trips and actual departures, verifying both prefix and through-clearance returns. We kept each pair's actions and traffic fixed. Rows give the number of rankings that favored lower mean trip time loss plus departure delay. Exact or near ties within 1e−8 are excluded.

| Scoring rule | Phase 8 trajectories | Phase 10 trajectories |
|---|---:|---:|
| Existing discounted halted plus pending cost | 86/120 | 88/120 |
| Discounted halted only | 81/120 | 86/120 |
| Undiscounted halted plus pending cost | 108/120 | 113/119 |
| Undiscounted halted only | 94/120 | 98/120 |
| Discounted first 120 seconds exactly | 54/120 | 71/120 |

The current through-clearance reward favors switching in 58 of 120 Phase 10 states, while the actual policy switched in seven. The reward alone does not prescribe near-universal holds. Dropping pending vehicles did not improve delay agreement. Removing time discounting from the scoring calculation improved agreement on common non-tied pairs by 18.3 percentage points [1.7, 39.2] and 21.0 points [6.7, 35.8]. This is a diagnostic of a mismatch with the service objective. Setting the training discount to one would also change value scales, continuation requirements and optimization. No such change was made.

Intervals are exploratory 95% crossed bootstrap percentiles with 5,000 draws, five seeds and four development traces per traffic regime. Both schedules and repeated observations remain grouped within each seed and trace. The two policy families visited different states. The results describe these histories, with no new test traffic or independent confirmation.

## Recommendation

Keep Phase 8 as the benchmark. Before any new campaign, propose a short matched early-training ablation. Repeat only the first 150 updates using the identical saved replay and sample order. Compare full windows, immediate hard cuts and hard cuts allowed only after a common minimum elapsed horizon with a longer cap. Measure the same-state gap at updates 1, 10, 25, 50, 100 and 150. Freeze the replay to block feedback from new actions. If the duration floor prevents the split, isolate replay reweighting and discounting in separate follow-ups. No training was run or authorized in this phase.

## Evidence

See README.md for commands. runs/phase13-9fbngrpt contains reconstructed sample and checkpoint statistics, runs/paired13-1bb09h9m contains the paired initial targets, runs/reward13-uqmfjsuw contains re-scored outcomes and runs/analysis13-5v_p2461 contains the summaries. The data archive includes those tables, scripts and hashes. The 65 distinct checkpoint files include five shared warm-ups plus 60 later model pairs. No changes were made to models, replay, reward, the original projects or final test traffic.
