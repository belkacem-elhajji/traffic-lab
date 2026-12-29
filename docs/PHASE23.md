# Phase 23 — Matched replay under frozen controllers

**160 verified HOLD/SWITCH pairs are available for offline comparisons.** Each branch reaches the requested 1,800-second minimum and has a legal successor. None of the 56,755 subsequent free choices disagreed with the frozen collection policy when evaluated using the controller's single-state inference path. The dataset remains small and strongly concentrated on a switching policy. It is suitable for testing the replay pipeline and comparing learning signals. It cannot establish how well a newly trained controller will generalize.

## Collection and isolation

We generated 80 new training demands, trace IDs 1300–1379, alternating directional and surge. The simulator seed is trace + 10000. No earlier diagnostic branches were recycled. Each route was generated once and reused for one pair at each junction. The two pairs on one trace are correlated. Traffic, timing and source hashes are in the local run manifests.

Phase 15 A, seed 11, update 750 supplied a single frozen pair of J1 and J2 controllers. This reference makes the continuation consistent across samples and had shown some variation in earlier validation. We verified checkpoint hashes, model shapes, labels, zero exploration and unchanged weights. No optimizer or training was run.

To provide later green ages as well as age 30, the intervened light followed a fixed pre-intervention clock that switched at its assigned age until the intervention. The other light followed its frozen policy throughout. We preassigned 30, 35, 45 and 55 seconds, both phases, and search starts at 400 or 700 seconds. At the first matching free choice with at least ten stopped vehicles at the junction, we forced one action. No fallback to a different phase was needed. After that decision both controllers acted greedily. These are deliberately selected states. The prefix before intervention is not an on-policy training episode.

For each pair we restarted SUMO with identical inputs and seed. We checked equal pre-action SUMO snapshot XML root hashes, signal and queue log prefixes, observations, clock, decision index, simultaneous action at the other junction, legal masks and applied actions. HOLD allowed a new choice after one second and SWITCH after 33. Branches keep the same rule afterward, while their actual actions can diverge as traffic changes.

## Quality gates

| Check | Result |
|---|---|
| Fresh traces and physical starting states | 80 traces, 160 distinct snapshot hashes |
| Replay input diversity | 160 distinct junction and local-state combinations |
| Action balance | 160 HOLD, 160 SWITCH, paired within each state |
| Junction, regime and phase | 80 pairs per junction, per demand regime and per phase |
| Green ages | 40 pairs at each of four ages |
| Incoming congestion | 10–90 stopped vehicles |
| Pressure advantage | 113 favor red by at least 5, 39 favor green by at least 5, 8 close |
| Completed histories | 320/320, no timeouts, collisions, teleports or log warnings |
| Legal long windows | 320/320 per variant, mean 1,815.9 s, all bootstrap |
| Reconstructed data | 1,600 observed windows verified from exported timelines |
| Frozen action agreement | 56,755/56,755 choices across both lights |
| Regression suite | 126 tests passed, simulator parity 322 trips and 3,198 signal samples |

We checked every recorded interval against underlying counts and matched every subsequent legal decision at both lights to the signal logs. The standalone loader reconstructed the reward, legal endpoint, duration and discount from the exported per-second counts and choice lists. Raw snapshots, manifests and trip records remain in the project run folder.

**Audit exception resolved.** The first audit stopped on trace 1339, J2 intervention, SWITCH branch. At J1 second 1332, batched float32 inference gave a SWITCH-minus-HOLD gap of −0.0001831. The actual single-state path gave +0.0000610 and selected SWITCH. We preserved the incomplete audit, repeated the entire audit with the same single-state path used by the controller, and logged one batch disagreement. No trajectory was modified or removed. The native parity launch retried once and passed.

## How well do the recorded costs distinguish the two actions?

Every comparison uses the lower mean timeLoss plus departDelay through clearance per scheduled vehicle. Exactly 80 states favored HOLD and 80 favored SWITCH, with no delay ties. This balance arose from recorded outcomes. It was not a selection filter. Each prefix score uses both observed futures. These are hindsight comparisons with no future Q estimate, not live controller performance.

| Prefix signal | Correct out of 160 | Mean extra delay, s | 95% interval, s | RMS divisor |
|---|---:|---:|---:|---:|
| Original stopped + pending, .995, 120 s | 79 | 12.33 | 9.49–15.27 | 1.00 |
| Same cost and discount, 1,800 s | 97 | 7.31 | 4.96–10.06 | 2.74 |
| Outstanding, .995, 1,800 s | 106 | 5.45 | 3.53–7.61 | 3.19 |
| Outstanding, .9995, 1,800 s | 135 | 1.70 | 0.78–2.87 | 25.27 |
| Outstanding, 1, 1,800 s | 140 | 1.13 | 0.48–1.95 | 38.94 |

All windows end at the first free decision at or after their minimum. Excess delay is zero for a correct choice and the difference in trip delay for a wrong one. Intervals use 5,000 resamples of whole traces within regime, keeping both junctions together. There is only one controller seed. Uncertainty across continuation seeds is unknown.

The .9995 candidate chose the lower-delay branch in 65/80 directional and 70/80 surge cases. Mean excess delay was 0.80 and 2.60 s respectively. The initial frozen action and fixed 30 each agreed in 50.0% of cases, fixed 42 in 50.0%, Max Pressure in 49.4%, actuated in 48.1%. These are initial choices under the common frozen continuation. No full control policies were ranked. Service tables include per-run and aggregate delay, p95, completion, stopped time, worst approach, queue tails and safety.

Divisors would match each prefix RMS to the new dataset's original-prefix RMS of 258.58. They are descriptive and have not been applied. Do not copy the Phase 22 factors to this different distribution. For any fold-based study, estimate scale on the fitting traces alone. Long branches average 55.5 intervened-light decisions inside the return. The endpoint remains nonterminal on every branch, so the data cannot teach terminal handling by themselves.

## Remaining limits and next step

The controllers switched 55,899 of 56,755 later choices (98.49%). On the same recorded inputs, Phase 17 balanced seed 11 disagreed on 856 choices and matched 248/320 entire continuations. Balanced seed 37 disagreed on 50.78% of choices and matched no complete path. This tests action agreement on recorded states, not what the other policies would have experienced.

Each light has 80 independent pair keys or 160 branch rows. This is below the project's 2,048-entry warm-up per learner. Repeating rows cannot add traffic diversity. There are just eight near-balanced pressure states and no low-load starts. Keep this release as a frozen-policy dataset. Before training, expand coverage of near-balanced queues, lower loads and terminal states. If collecting alternative continuation policies, label them separately and compare at the same anchors. Do not silently pool conflicting value targets. Preserve trace-level splits and report continuation drift as weights change.

## Reproduction

See RESEARCH_LOG.md Phase 23 and the portable loader instructions. Collection took 383.69 s with five workers. Python 3.12.16, CPU PyTorch 2.9.1, SUMO 1.22.0. All 116 legacy file hashes matched. No original project, prior checkpoint or prior evidence changed. Final evaluation demand stayed sealed.
