# Phase 41 — Which reward reduces switching bias?

**Keep B as the next experimental reference.** Duration normalization reduced immediate switching, improved surge delay over A and cleared every run. No learned agent beat the strongest baseline in any regime. C reacted most often to queue changes but often moved in the opposite direction and failed one directional validation run.

## Delay and completion

Seconds per scheduled vehicle, lower is better. All three agents ran five seeds. The table uses the four light, three directional and four surge routes completed by every controller and seed. The failed trace remains in completion and censored metrics for every policy.

| Controller | Light | Directional | Surge | Validation failures |
|---|---:|---:|---:|---:|
| A · original | 33.23 | 701.03 | 1147.88 | 0/60 |
| B · duration-normalized | 34.36 | 661.29 | 1079.21 | 0/60 |
| C · improvement | 36.01 | 735.51 | 1081.53 | 1/60 |
| Fixed 30 | **29.62** | 708.86 | 1084.98 | 0/12 |
| Fixed 42 | 34.87 | 740.25 | **1067.09** | 0/12 |
| Actuated | 36.02 | 600.92 | 1131.50 | 0/12 |
| Max-pressure | 30.08 | **470.96** | 1256.70 | 0/12 |

- **Light.** B added 1.13 seconds versus A [−1.48, 3.86] and 4.73 versus fixed 30 [2.12, 7.18].
- **Directional.** B saved 39.74 versus A on the three common routes [−86.72, 18.45] but added 190.33 versus pressure [141.89, 243.06]. Using all four routes for the complete A and B pair gives A 726.10 and B 678.61, a change of −47.49 [−108.52, 13.08]. B improved three of five seed means. Across all four routes, entry wait fell from 462.48 to 410.17, still above pressure at 255.20. On common routes the worst-origin mean increased from 1247.61 to 1338.00.
- **Surge.** B saved 68.66 versus A [−131.55, −12.70] and 177.48 versus pressure [−243.79, −114.53]. B was 12.12 slower than fixed 42 [−21.85, 48.66]. Its 2.31-second advantage over C was uncertain [−52.48, 54.68]. Four of five B seeds improved on A. Seed 71 was about 2.3 seconds worse.
- **Failure.** C seed 23 on 2604 reached the cutoff with 774 of 990 arrivals, 130 on the road and 86 still outside. No specific physical cause was established. Directional mean time outstanding through arrival or cutoff was 768.54 for A, 721.05 for B, 830.38 for C and 526.07 for pressure, using all four traces. All 450 training episodes cleared. There were no collisions or teleports in 678 runs.

## Is switching bias reduced?

Mean percentage of decisions choosing immediate switch, with each seed and route equally weighted. The last column is the overall share choosing the largest extension, also averaged by run.

| Agent | Light | Directional | Surge | Overall switch | Overall +15 s |
|---|---:|---:|---:|---:|---:|
| A | 42.42 | 87.55 | 87.33 | 72.43 | 12.25 |
| B | 21.28 | 11.44 | 15.71 | 16.14 | 35.25 |
| C | 38.45 | 15.94 | 11.22 | 21.87 | 34.98 |

The Phase 40 headline pooled decisions, giving longer runs more weight. On the exact same 9751 A states, A switched immediately 80.3% of the time, B 16.0% and C 18.3%. Changing the reward clearly shifted the duration preference even with observations held fixed. This does not establish that the new duration is better at each state. B seed 11 selected +15 seconds on 76.6% of decisions averaged across runs, versus 5.3% for seed 37. The reward can replace one strong timing preference with another.

| Common queue swaps | Changed duration | Longer when green queue larger | Shorter |
|---|---:|---:|---:|
| A | 299/5689 (5.3%) | 111 | 188 |
| B | 1050/5689 (18.5%) | 584 | 466 |
| C | 3022/5689 (53.1%) | 868 | 2154 |

**Next experiment.** Keep B frozen. Compare its directional decisions with pressure on matched states, especially when they disagree. Include a pressure controller with the same four durations to separate limitations of timing flexibility from learned decisions. Check pending wait and worst-origin service before another training campaign. Do not select one lucky seed.

## What changed

At green age 30 each model selects 0, 5, 10 or 15 additional seconds. A three-second yellow follows the switch. The next decision normally arrives 33, 38, 43 or 48 seconds later. Each arm uses the same 32 inputs, shared two-junction dueling Double DQN, target network, replay algorithm, discount of 0.9995 per second and terminal handling. The online network chooses the next action and the target evaluates it.

- **A, original.** At each second, count vehicles due but unfinished across the network, including those outside, plus twice the local stopped count. Negate, divide by 10000 and sum with discount over the decision interval.
- **B, duration-normalized.** Multiply A's running sum by (1 − γ³³)/(1 − γᵈ) for actual interval length d. This equalizes the immediate cost at constant load. It changes the objective and retains the actual γᵈ bootstrap. It does not guarantee unbiased choices.
- **C, improvement.** At each endpoint add the absolute pressure difference between the two phases to the same unfinished plus twice-stopped count. Phase pressure sums incoming queues minus mean downstream queues by lane. Reward is the starting level minus the ending level divided by 100. A sustained high backlog earns zero while unchanged. Without discount the changes would telescope, so this is not a direct measure of total delay. Magnitudes differ across reward designs.

All arms add the same discounted 120-second outstanding penalty at the 6000-second cutoff and bootstrap zero on the last transition. An early terminal interval uses its actual length.

## Matched pilot

Five CPU workers. Each arm starts from random weights for seeds 11, 23, 37, 53 and 71, with identical initialization within seed. Each received the exact Phase 40 routes in order, training 1100–1129 and validation 2600–2611, cycling light, directional and surge. SUMO seed equals trace plus 10000. No old trained weights loaded. All 15 learners got 30 episodes × 64 Adam updates of 64 samples, or 1920 updates each. Learning rate 0.0005, Huber loss, gradient cap 5, nine target copies every 200 updates. Epsilon went from 1 to 0.1 by episode 24 and stayed there. Policies are frozen during each rollout. Once choices differ, trajectories, replay memories and random stream consumption can differ. The budget matches episodes and optimizer updates, not decision counts or elapsed seconds.

Validation scores the final checkpoint only with exploration off. The comparison uses four common traces per regime, matched input hashes, no warm-up, demand through 1500 seconds and drain to 6000. Fixed 30, fixed 42 (scripted), actuated and max-pressure were rerun once per validation route. The last two can reconsider every second and hold to 60 seconds. Learned agents commit to one duration and can hold to 45. The comparison between learned agents isolates reward design within these limits.

Failure counts precede delay. Trip delay is SUMO time loss plus departure delay per scheduled vehicle, averaged equally across traces and seeds. Complete-trip statistics use the same traces completed by every controller and seed within a regime. Outstanding time and entry wait count unfinished vehicles through the cutoff. The summary includes p95, stopped time, worst origin, completion at 1500 and queue tails. Paired differences are arm minus reference. Intervals use 5000 crossed bootstrap draws of paired seeds and traces within regime, keeping deterministic baselines shared. Four routes per regime, repeated use of Phase 40 validation traffic and multiple comparisons limit confidence. These are development results. Final test demand stayed sealed.

Switch means choosing zero extension at age 30. The results distinguish actual greedy behavior from sensitivity on identical inputs. For each seed all three final networks also saw the same A validation observations. For eligible contrasts, exchange current and previous queues between external green and red lanes with at least five vehicles' difference, recompute pressure and hold moving counts, peer and connector information fixed. The Phase 40 probe excludes combinations over its normalization limit. These synthetic pairs are correlated and may not all be reachable. More green with a larger queue is a directional check, not proof of optimality.

## Evidence and reproduction

Base 0cf66f6, Python 3.12.16, CPU torch 2.9.1, SUMO 1.22.0. Training and validation including native/scripted parity took 554.7 s with five workers. The audit verified all 15 initializations, 28800 total updates, 60 checkpoint files, frozen validation decisions, applied durations, signals, inputs, trip counts and rewards reconstructed from logs. A and all baselines reproduced Phase 40 signals, queues and trip records. A also reproduced weight hashes. All 196 tests and 116 legacy checks passed.

Source routes are in runs/phase40-1o3x881c. Raw campaign runs/phase41-_pi01e6r, audit runs/audit41-ku8zra8n, seed details runs/detail41-d89gwwaw. Compact outputs in results/phase41. The first command trains a fresh campaign. Substitute the newly printed folders for repeat audits.

    .\.venv\Scripts\python.exe -m research.phase41.pilot
    .\.venv\Scripts\python.exe -m research.phase41.audit runs/phase41-_pi01e6r
    .\.venv\Scripts\python.exe -m research.phase41.detail runs/phase41-_pi01e6r runs/audit41-ku8zra8n
    .\.venv\Scripts\python.exe -m unittest discover -s tests
