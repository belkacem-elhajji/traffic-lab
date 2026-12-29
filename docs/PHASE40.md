# Phase 40 — Fresh Double DQN pilot

**All five agents varied their decisions with traffic, but the learned policy was usually an immediate switch. It did not beat the strongest baseline in any demand regime.** Keep these checkpoints for diagnosis. There is no case here for replacing the baselines or scaling up the same configuration.

## Frozen validation

Mean SUMO time loss plus departure delay in seconds per scheduled vehicle, lower is better. Each regime used four validation routes. Double DQN averages all five seeds on the identical routes. All 150 training and 108 evaluation runs cleared by 6000 seconds, with zero collisions and teleports. This small panel cannot establish gridlock prevention.

| Controller | Light | Directional | Surge |
|---|---:|---:|---:|
| Double DQN | 33.23 | 726.10 | 1147.88 |
| Fixed 30 | **29.62** | 729.62 | 1084.98 |
| Fixed 42 | 34.87 | 759.48 | **1067.09** |
| Actuated | 36.02 | 618.63 | 1131.50 |
| Max-pressure | 30.08 | **483.63** | 1256.70 |

| Seed | Light | Directional | Surge | Immediate switch / decisions |
|---|---:|---:|---:|---:|
| 11 | 31.81 | 730.51 | 1158.89 | 1712 / 2005 |
| 23 | 33.18 | 731.66 | 1141.44 | 1444 / 1939 |
| 37 | 31.70 | 715.11 | 1169.88 | 1603 / 1937 |
| 53 | 35.03 | 726.16 | 1137.83 | 1567 / 1925 |
| 71 | 34.41 | 727.04 | 1131.34 | 1500 / 1945 |

Relative to the best observed controller per column, delay increased by 3.60 [1.93, 5.26], 242.47 [213.83, 273.19] and 80.78 [39.92, 135.44] seconds. On surges the agent did beat max-pressure by 108.82 [30.18, 195.71] seconds. It also reduced surge p95 delay versus fixed 42 (2297 vs 2416) and worst-origin mean (1616 vs 1785), despite worse average delay.

Directional traffic was the largest weakness. Mean entry wait was 462.48 seconds against 255.20 for pressure. By second 1500 the agent had served 52.31% versus 60.13%. Worst-origin delay was 1336 versus 1131. The entry gap accounts for much of the overall delay difference. Summary CSV includes all paired differences, p95 delay, stopped time, worst origin, queue tails, completion, censored outstanding time and entry wait. Intervals use 5000 crossed bootstrap draws resampling model seeds and matched traces within regime. Four routes per regime, multiple comparisons and post hoc baseline ranking limit inference.

## Did the agent adapt?

| Regime | Switch now | +5 s | +10 s | +15 s |
|---|---:|---:|---:|---:|
| Light | 703 | 154 | 348 | 399 |
| Directional | 3269 | 108 | 159 | 197 |
| Surge | 3854 | 126 | 192 | 242 |

1. On actual greedy trajectories, compare pairs of decisions with identical intersection, current phase, peer phase and peer age. Own green age is always 30. Actions differed on 7.0–23.3% of matched pairs across all regimes depending on seed, but only 2.0–7.0% within directional runs. Differences at fixed signal settings show input sensitivity. These pairs overlap heavily and do not establish benefit.
2. As a secondary controlled probe, take the first eligible pair of external green and red lanes differing by at least five stopped vehicles. Exchange queue levels and 30-second trends, update pressure and hold moving counts, connector state, network totals and signal timing fixed. Exclude cases exceeding the 40-vehicle normalization scale after exchange. These are synthetic inputs, with no guarantee that both are reachable. They test sensitivity, not optimal actions. There were only 25 eligible light cases.
3. On the exact same 5689 paired inputs, random initial weights changed duration 1007 times (17.7%). Trained weights changed it 299 times (5.3%). Of those, 111 gave longer green when the green queue was larger and 188 gave shorter green. On surges the split was 26 versus 125. More green need not always be optimal. This weak and inconsistent response, together with directional delay, is poor evidence of useful adaptation. The behavior table also compares episodes 0, 10, 20 and 30 on final validation observations, without running earlier models as controllers.

## What changed

- Each seed initializes one new shared dueling Double DQN for J1 and J2, with a junction indicator. The two hidden layers have 64 ReLU units each. The 32 inputs cover green and red queues, moving traffic, 30-second changes, downstream queues, pressure, both connector directions, peer queues and phase clock, pending and outstanding vehicles, recent arrivals, junction and phase. The peer queue grouping during yellow refers to the preceding green. Pending counts require simulator demand accounting. No future scheduled arrivals are exposed.
- Decisions at age 30 choose a single 0, 5, 10 or 15 second extension, then switch. This yields 30–45 s greens under the shared 30–60 s safety envelope and three seconds of yellow. Actuated and pressure retain their standard per-second decisions through age 60. This difference in action flexibility matters. There is no scripted prelude.
- Every second after a decision contributes minus (all due but unfinished vehicles + twice locally halted vehicles) / 10000. Pending vehicles are included once in the outstanding term. A timeout incurs a further 120 seconds of outstanding cost, unused here. One transition runs to the next age-30 decision at that junction, 33–48 seconds, or episode end. Discount is 0.9995 per second. Terminal bootstrap is zero. At decision times all four durations are legal. Online argmax selects the next duration and a separate target network evaluates it. These choices test a combined redesign, so individual effects cannot be separated.
- Each seed saw 30 identical training routes 1100–1129 cycling light, directional and surge. The simulator seed is trace + 10000. Replay grows independently per seed, with uniform batches of 64. After each episode 64 Adam updates use learning rate 0.0005, Huber loss and gradient norm cap 5. Target copies every 200 updates gave nine per seed. Epsilon declined from 1 to 0.1 by episode 24, then stayed at 0.1. There were 10266 exploratory draws among 22844 training decisions. Validation used episode 30 only, epsilon zero and no updates. All five seeds are reported.
- SUMO validation seeds used routes 2600–2611 once each, with matched network, step, horizon, clearance rules and drain. Fixed 42 is the scripted comparator, with native parity checked separately. No final test access, prior checkpoint reuse, real-world control or external publication.

## Recommendation

Do not start a longer run yet. On matched directional states, compare predicted duration advantages with actual outcomes under the same frozen continuation. Include immediate switching, 5, 10 and 15 seconds and the timing chosen by pressure. Test whether the short choices follow from charging a longer action more seconds of negative cost before bootstrapping, weak estimates of future value, or restricted action timing. This pilot alone cannot identify the cause.

## Reproduction and verification

Base eb42463, Python 3.12.16, CPU torch 2.9.1, SUMO 1.22.0. Five workers took 247.8 seconds including parity, training and validation. The 25-minute guard was not reached. All 116 legacy hashes and native/scripted parity passed. The audit verified assignments, weights, actual durations, trip accounting, pending inputs and discounted returns against raw logs, and reproduced all 9751 greedy actions from the saved final weights. A probe unit fixture initially selected an excluded connector. Correcting its lane index gave 192 passing tests. No training or evaluation code changed for that correction.

Raw runs and checkpoints at runs/phase40-1o3x881c. Audits at runs/audit40-5_zcqtrj and runs/probe40-kwge3_yg. Use results/phase40 for compact files. Each seed has initial and episode 10, 20 and 30 checkpoints. Commands below create new output folders. The first starts a new training campaign. Substitute its printed path in the subsequent commands.

    .\.venv\Scripts\python.exe -m research.phase40.pilot
    .\.venv\Scripts\python.exe -m research.phase40.audit runs/phase40-1o3x881c
    .\.venv\Scripts\python.exe -m research.phase40.probe runs/phase40-1o3x881c
    .\.venv\Scripts\python.exe -m unittest discover -s tests
