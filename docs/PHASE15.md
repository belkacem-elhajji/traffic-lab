# Phase 15 · Do the controllers adapt after 750 updates?

**No consistent adaptation emerged.** A showed a small response confined to one junction network. C and D did not change decisions in any controlled edit. Across the 30 networks, 29 made the same free choice throughout their frozen SUMO evaluations. The results support keeping A as the reference and investigating the training signal before increasing the update budget.

## Controlled comparison

| Arm | Return rule | Average seconds, hold / switch | Mean seconds | Short nonterminal |
|---|---|---:|---:|---:|
| A | Uncorrected to 120 seconds | 133.22 / 131.62 | 132.41 | 0 |
| C | Protect 120 seconds, then cut on disagreement up to 240 | 150.57 / 148.85 | 149.70 | 0 |
| D | Uncorrected to 240 seconds | 243.81 / 248.58 | 246.23 | 0 |

All endpoints fall at the next free decision, so actual elapsed time can exceed the nominal limit. True completion ends the return early. C cut before its nominal endpoint on 90.60% of sampled windows. The correction operated even though it rarely changed the final policy relative to A.

A and C resumed the verified Phase 14 weights, target, Adam state and replay RNG at update 150. D began at the identical original unoptimized weights for each seed and junction. D reproduced the Phase 14 sample order for the first 150 steps. The experiment totals 750 updates per network. The five seeds (11, 23, 37, 53, 71) have two independent junction networks each. Every arm saw 960,000 matching draw positions including repeated samples (472,428 holds and 487,572 switches). The sampled starts match across arms within seed and junction. The return endpoints deliberately differ.

We held the Phase 14 episode 1–16 replay buffer fixed. No on-policy data entered training. We chose the previously used 250-update target schedule for all arms, with verified copies at 250, 500 and 750. The last copy does not affect the online predictions reported at 750. Architecture, reward, per-second discount 0.995, Adam learning rate 0.0003, batch size 128 and gradient clipping remained unchanged. This design tests additional optimization on fixed experience. It does not test the effect of gathering new experience.

## Did traffic change the action?

The primary test used 6,886 matched edits of validation inputs from Phase 9 across five seeds, for 34,430 paired comparisons per arm per checkpoint. Phase, junction, green age and legal mask stayed fixed. The bank includes red and green queue changes, moving vehicles, demand reversal and downstream congestion. We also evaluated 4,418 original states per seed, checking for variation within each phase and age. The same observations were reused across checkpoints. They are not independent trials.

| Update | A changes | C changes | D changes |
|---:|---:|---:|---:|
| 150 | 0 | 0 | 0 |
| 250 | 0 | 0 | 0 |
| 350 | 0 | 0 | 0 |
| 450 | 0 | 0 | 0 |
| 500 | 0 | 0 | 0 |
| 600 | 0 | 0 | 0 |
| 750 | 3 | 0 | 0 |

All three changes came from A, seed 11, J1. Two longer green queues changed switch to hold and one demand reversal changed hold to switch. In original states this network switched 2,785 times out of 2,786. It held 15 times out of 1,040 free choices during frozen SUMO evaluation. No other learned network varied its action there. On the fixed bank, the trace-weighted C minus A difference in flip rate was −0.0065 percentage points [−0.0262, 0]. C and D had no observed changes. Zero observed variation does not establish equivalence elsewhere.

| Controller | Overall edit flip rate | Demand reversal flip rate |
|---|---:|---:|
| A | 0.0087% | 0.082% |
| C | 0% | 0% |
| D | 0% | 0% |
| Fixed 30 or 42 | 0% | 0% |
| Actuated | 1.70% | 31.97% |
| Pressure | 12.52% | 79.10% |

The rule controllers were evaluated once on the same input pairs. Flip rates measure sensitivity, not decision quality. A timer can vary with age while remaining insensitive to traffic. The actuated and pressure controllers confirm that the edits can change a traffic-responsive rule's choices.

### Why aggregate hold rates can mislead

At the first legal opportunity on the separate Phase 12 bank, A and C held on 72/240 states and D on 96/240. On the broader real-state bank A had three always-hold networks, six always-switch and one nearly always-switch. C had three always-hold and seven always-switch. D had four always-hold and six always-switch. Changing which constant a network chooses between checkpoints is different from reacting to traffic within a checkpoint.

The networks' predicted values did respond. For example, reversing demand shifted the switch-minus-hold gap by 0.53, 0.48 and 0.42 reward units on average in absolute value for A, C and D. The mean absolute starting gaps were 4.43, 4.29 and 4.86 respectively. Most changes therefore left the same action ahead.

## Frozen SUMO outcomes

We ran 180 simulations on the 12 Phase 12 validation traces (2120–2131). Both junctions acted greedily from an empty network. We matched demand hashes, simulation seeds, code, simulator settings, 1,500-second demand horizon and 6,000-second clearance limit to the archived comparison. All 180 cleared, with zero recorded collisions or teleports. The 48 matched baseline results come from Phase 12. No final test demand was opened.

| Controller | Light | Directional | Surge |
|---|---:|---:|---:|
| A | 37.29 | 710.38 | 1081.44 |
| C | 37.29 | 710.38 | 1084.59 |
| D | 39.04 | 724.55 | 1116.64 |
| Fixed 30 | 31.18 | 703.27 | 1068.42 |
| Fixed 42, diagnostic | 35.36 | 731.36 | 1016.93 |
| Actuated | 36.08 | 581.93 | 1014.60 |
| Pressure | 31.37 | 461.87 | 1112.12 |

Values are mean time loss plus departure delay in seconds per scheduled vehicle. Each learned cell weights five seeds and four traces equally. Fixed 30 had lower mean delay than each learned arm in all three regimes. A, C and D exactly reproduced its signal phases and queues in 23, 24 and 24 of 60 runs, respectively.

A and C matched queue histories in 59/60 cases. The only difference was surge trace 2122, seed 11. C averaged 3.16 seconds more delay in surge [0, 18.93]. C and D differed only for seed 37. C minus D delay was −1.75 [−5.36, 0] in light, −14.16 [−43.82, 0] in directional and −32.05 [−106.52, 0] in surge. These differences are too concentrated to establish a reliable advantage. The intervals are exploratory 95% crossed bootstrap percentiles from 5,000 draws over seeds and demand traces within regime. The service tables retain horizon completion, p95 delay, stopped time, queue tails, worst-origin service and paired comparisons against each baseline.

## What to investigate next

As a secondary check, the archived Phase 8 network pairs at 750 updates with the same target period gave 145 flips on the same edits. All came from one network (seed 23, J2) and exclusively from downstream edits. That earlier run added new traffic during training and sampled different replay entries. It is context only. It does not isolate a causal effect of refreshing replay.

Before further training, inspect whether the relative value of switching varies with traffic in the training examples. Compare action gaps against matched hold/switch outcomes at the same clock, split by queue imbalance and congestion. Check whether both actions have enough support in comparable states. The current results provide little reason to extend the same fixed-buffer run solely by adding updates.

## Reproduction

See README.md and results/phase15. The pilot used 77.72 seconds of wall time for the new work excluding Phase 14. Frozen validation took 162.33 seconds with five workers including parity, which matched 322 trips and 3,198 signal observations. Python 3.12.16, CPU PyTorch 2.9.1 and SUMO 1.22.0. All 87 tests passed. Verified 210 snapshots, prior model hashes, source inputs and 116 legacy files. No updates beyond 750, original project edits or publication.
