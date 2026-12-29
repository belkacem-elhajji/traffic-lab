# Phase 18 — Which reward prefers the lower-delay decision?

**Long-term consequences mattered much more than small changes to the first 120 seconds.** For the existing stopped-plus-pending cost, changing the per-second discount from 0.995 to 0.999 increased agreement with eventual delay from 45 to 67 of 76 completed pairs through clearance. On the first 120 seconds it moved from 41 to 43. No model was trained. These are realized branch outcomes under one continuation rule.

## Matched intervention

Use the 20 archived directional and surge training demands in 1000–1029, each with its archived SUMO seed. No validation or final demand was added. On the natural Max Pressure trajectory, take the first legal age-30 decision with at least ten stopped incoming vehicles per light and green phase, starting at 400 or 800 seconds (rotated by light, phase and replicate) and before second 1300. All 80 slots qualified.

For each opposite action, restart the same simulation from time zero with identical inputs and history. Before the intervention, verify equal SUMO snapshot XML root hashes (excluding file header), signal and queue log prefixes, observations, decision index and clock. Verify route hash, seed, simulator settings, config and code. Force just one opposite action. Both signals follow Max Pressure thereafter, subject to the same legal timing and yellow transitions. HOLD allows another choice after 1 second. SWITCH requires 33 seconds to the next choice. Subsequent actions may differ because the traffic evolves differently. This is a one-decision comparison, conditional on that continuation and future arrivals. It does not identify a globally optimal policy.

Twenty reference runs each supply four natural branches. Eighty opposite runs supply the other branches. Of 100 distinct histories, 97 cleared. No collisions or teleports were recorded. The simulator parity check matched 322 trips and 3,198 signal samples. All 116 legacy hashes matched and 99 tests passed.

## Outcome and scoring

The primary outcome is mean SUMO timeLoss plus departDelay across all scheduled vehicles through clearance. Pairs have identical pre-decision costs. Positive delay differences in pairs.csv mean switching was worse, while positive reward differences favor switching. A reward gets credit for preferring the lower-delay branch. Ties split credit (none on the complete panel). Excess delay is the cost of choosing that reward's preferred branch above the better branch, averaged across all complete pairs, in seconds per scheduled vehicle.

Three negative per-second rewards divide counts by 100. Queue counts stopped vehicles on monitored incoming lanes plus due vehicles awaiting insertion. Stopped omits those awaiting insertion. Outstanding counts all due vehicles still unfinished at the end of the second, including moving vehicles. Compute returns from intervention time at per-second discounts 0.995, 0.999 and 1, for 120 and 240 common seconds and through each branch's clearance. Verify the current through-clearance return against the recorded variable-duration intervals. The short windows are realized prefixes without bootstrap values, not the complete learning target.

| Cost | Discount | 120 s correct | 240 s correct | Through clearance correct | Through clearance excess delay |
|---|---:|---:|---:|---:|---:|
| Stopped + pending | .995 | 41 | 43 | 45 | 9.48 |
| Stopped + pending | .999 | 43 | 42 | 67 | 1.00 |
| Stopped + pending | 1 | 42 | 42 | 72 | 0.07 |
| Stopped only | .995 | 44 | 44 | 45 | 10.43 |
| Stopped only | .999 | 41 | 42 | 61 | 1.37 |
| Stopped only | 1 | 41 | 41 | 62 | 1.94 |
| Outstanding | .995 | 43 | 43 | 51 | 5.25 |
| Outstanding | .999 | 44 | 41 | 69 | 0.61 |
| Outstanding | 1 | 44 | 41 | 76 | 0.00 |

Denominator 76 in each column. The integral of outstanding vehicles closely tracks total scheduled-to-arrival time. Its perfect undiscounted agreement here is a useful accounting check with substantial outcome overlap. It is hindsight, not independent evidence that a learned policy can predict the better decision. For example, on surge 1026 at J2 second 406, switching added 165.96 seconds per vehicle. The current discounted return narrowly favored switching (+0.15), while 0.999 favored holding (−298.83).

The .999 change improved through-clearance agreement from 25/40 to 35/40 on directional and 20/36 to 32/36 on surge. Overall gain was 28.9 percentage points (95% paired bootstrap interval +18.4 to +39.5). Resample whole traces 5,000 times within regime, keeping shared histories together. Only 19 independent demand clusters contributed complete pairs. These intervals are exploratory with multiple comparisons and one simulator seed per demand. Restricting to the 73 pairs with at least 1 s delay difference gives 42, 65 and 71 correct for stopped plus pending at .995, .999 and 1.

## Action benchmarks

Max Pressure selected the lower-delay action 48/76 times (7.02 s average excess delay), actuated 36/76 (16.91 s), fixed 30 switching immediately 41/76 (10.70 s), fixed 42 holding at age 30 35/76 (17.27 s). These use only the initial action, then common pressure continuation. The reward comparisons use both futures. They cannot be treated as operational controller scores. Full per-history service, p95 delay, stopped time, worst approach, queue tails, completion and safety are in runs.csv.

## Incomplete traffic and support

All four incomplete pairs came from surge 1023. The natural reference and two alternatives each had 1,207 of 1,465 vehicles unfinished at second 6,000. At J1 second 412 switching cleared while holding failed. At J2 second 433 holding cleared while switching failed. Current 120 and 240 second returns favored clearance in both. At seconds 841 and 861 neither branch cleared. Retain all four in censored.csv without assigning fictitious final trip delays. These cases are failures, and completed-pair percentages cannot be generalized to them.

Against the archived Phase 15 replay bank, none of 400 state-by-seed comparisons had both actions at the identical input. Only 4/400 had both within distance 4 and 86/400 within 12 using the Phase 16 vehicle-count distance at fixed junction, phase and age. These are repeated lookups across five buffers. The new pairs directly address this gap for the selected states. They share pressure continuations and should not be assumed representative of learned trajectories.

## Next step

Before updating weights, test how accurately frozen networks estimate the missing future cost beyond 120 seconds. Compare the observed tail advantage against the bootstrap advantage in matched reward units. Keep the .995 networks on their own scale and evaluate alternative discounts with realized tails as diagnostic references. Account separately for the policy mismatch with pressure. Then consider a controlled .995 vs .999 pilot with identical replay and initial weights. Avoid assuming undiscounted training will be stable.

RESEARCH_LOG.md Phase 18 gives reproduction commands. Raw simulation artifacts stay under runs. Simulation took 114.41 seconds and the main analysis took 11.75 seconds. No optimization, publication or deployment.
