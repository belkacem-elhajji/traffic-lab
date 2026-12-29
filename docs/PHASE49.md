# Phase 49 — Max Pressure with learned Double DQN adjustments

**Keep Agent B as the learned reference.** All five hybrids finished every validation trace. They increased mean directional delay against B for all five seeds and missed the secondary-road fairness criterion. The matched pressure rule alone failed one surge run. Neither merits replacing B across regimes.

## Paired validation

Mean trip timeLoss plus departure delay, seconds per scheduled vehicle. Each trace and model seed has equal weight. The first three numeric columns compare all controllers on the same completed traces. The final column includes trace 2611 for controllers that cleared all four surge traces.

| Controller | Light (4) | Directional (4) | Surge (3 shared) | Surge (all 4) |
|---|---:|---:|---:|---:|
| Hybrid | 35.01 | 784.48 | 1093.83 | 1112.44 |
| Agent B | 34.36 | 678.61 | 1063.36 | 1079.21 |
| Fixed 30 | 29.62 | 729.62 | 1083.23 | 1084.98 |
| Fixed 42 | 34.87 | 759.48 | 1051.68 | 1067.09 |
| Actuated | 36.02 | 618.63 | 1129.10 | 1131.50 |
| Standard Max Pressure | 30.08 | 483.63 | 1230.81 | 1256.70 |
| Pressure only, matched actions | 29.93 | 569.15 | 1176.67 | 1 failure |

On trace 2611 the matched pressure controller had 810 unfinished, including 616 pending entry at 6,000 s. The hybrid completed that trace for all five seeds. Mean scheduled-to-exit time censored at 6,000 s across all four surge traces was 1,669.70 s for matched pressure, 1,155.38 s for the hybrid and 1,122.16 s for B. On three shared surge completions, hybrid minus matched pressure was −82.84 s [−257.44, +59.61]. Directional delay increased by 215.32 s [168.61, 273.57] and light delay by 5.08 s [2.93, 7.11] against matched pressure.

### All four traces per regime against B

| Regime | Mean change, 95% interval | p95, hybrid / B | Stopped s, hybrid / B | Completion at 1,500 s (%) | p95 queue |
|---|---:|---:|---:|---:|---:|
| Light | +0.65 [−2.09, 3.96] | 80.94 / 78.57 | 20.75 / 20.29 | 96.07 / 95.94 | 10.15 / 10.10 |
| Directional | +105.87 [30.89, 186.72] | 2049.38 / 1816.17 | 227.79 / 203.23 | 50.50 / 53.72 | 118.05 / 113.50 |
| Surge | +33.23 [−4.74, 78.69] | 2316.25 / 2249.78 | 217.22 / 214.20 | 37.45 / 38.59 | 163.20 / 159.20 |

Intervals are paired percentiles from 5,000 crossed seed and trace resamples. Rule baselines ran once per trace. Four traces per regime and reused validation demand limit generalization. Light and surge differences against B remain uncertain. Secondary comparisons are exploratory.

### Road fairness

Hybrid minus B in seconds by entry origin on all paired traces, shown as mean / p95. Positive means worse. The planned criterion allowed no increase in secondary mean, p95 or unfinished counts. Trip delays include both junctions when traversed.

| Origin | Light | Directional | Surge |
|---|---:|---:|---:|
| E0 main | +0.43 / +0.61 | +114.12 / +235.13 | −79.05 / −200.86 |
| −E2 | +1.90 / +7.10 | +13.37 / +32.96 | +16.51 / +39.89 |
| −E3 | +0.86 / +3.44 | +7.75 / +15.95 | +77.32 / +108.93 |
| −E4 | −1.46 / −3.24 | +67.06 / +188.08 | +100.78 / +82.05 |
| −E5 | −0.09 / +3.38 | +63.96 / +157.79 | +30.22 / +5.94 |
| −E6 | +1.81 / +4.76 | +187.38 / +253.03 | +56.49 / +44.82 |

Four seeds increased each J1 side-road mean in directional traffic. Their mean intervals [−18.89, 51.74] and [−18.08, 30.43] include zero. The observed criterion failed and the study cannot rule out harm.

## What the hybrid learned

At age 30, the difference between current and opposing pressure uses inbound halted counts less mean downstream queues. In integer thirds of a vehicle the preferred extension is 0 for negative values, 5 for 0–7, 10 for 8–15 and 15 above that. This is the Phase 42 graded rule. The pressure-only control uses this exact timing. Standard Max Pressure can reconsider every second after minimum green.

For each five-second step away from the preferred action, subtract 0.10 from its Q score, then center the four adjustments to zero mean. The coefficient was fixed before training. Add this preference to B's trainable dueling network in the behavior policy, online action selection and target evaluation. The learner can override it. B's observation order, duration-normalized reward, optimizer, exploration, replay and signal safety constraints are unchanged.

On 8,086 frozen decisions, the hybrid chose 0, 5, 10 and 15 extra seconds 1,520, 1,076, 1,351 and 4,139 times. It chose longer than the pressure rule 5,106 times and shorter 270 times. In directional traffic it kept green on 1,374 of 1,631 decisions where pressure favored switching. This association is consistent with excessive holding. It cannot attribute delay to an individual action.

On 4,341 diagnostic external queue swaps using the same hybrid observations, the final hybrid extended longer for a busier green 1,059 times and shorter 841 times. At initialization these counts were 2,294 and 39. The pressure-only rule gave 2,686 and zero. These paired model queries change stopped load, trend and pressure and hold moving traffic fixed. They probe sensitivity without simulating the altered states. Increased variation alone does not demonstrate useful adaptation.

| Seed | Exploratory / training decisions | Light Δ vs B | Directional Δ | Surge Δ |
|---|---:|---:|---:|---:|
| 11 | 1922 / 4138 | −0.84 | +8.13 | −8.28 |
| 23 | 1882 / 4325 | +0.26 | +187.68 | +30.24 |
| 37 | 1898 / 4238 | +6.43 | +39.40 | +69.11 |
| 53 | 1898 / 4144 | +0.78 | +68.55 | +63.08 |
| 71 | 1919 / 4184 | −3.37 | +225.56 | +11.99 |

## Evidence and decision

Base 09c3838. Fresh online parameters matched B at episode zero for each seed. The pressure preference changes initial scores. Train 1100–1129, validation 2600–2611, SUMO seed trace + 10000, 1,500 s demand, no warm-up, 6,000 s cap, 30–60 s greens, 3 s yellow. Each agent used 1,920 updates, batch 64 and nine scheduled target copies. Epsilon declined from 1 to 0.1 and was zero in validation. All 20 snapshots checked. Five CPU workers took 289.78 s including parity. Seed 23 on training trace 1129 timed out with 920 unfinished, 726 pending. The failed training episode and terminal penalty were retained. All 330 runs audited, 149/150 training and 179/180 validation completed, zero collision samples or teleports. B and the four standard baselines reproduced archived signals, queues and trips. 227 tests and 116 legacy checks passed. Final test traffic stayed sealed.

In results/phase49, summary.csv and paired.csv use common completions for trip delay, tails and stopped time. Other measures cover all traces. matched.csv uses pair-specific common completions. runs.csv and origins.csv retain failures. response.csv and probes.csv use common frozen inputs. See the experiment history for commands.

**Recommendation.** Stop scaling this hybrid. Keep B as the learned reference and present the strongest rule for each regime as a benchmark. Before any further tuning or final test access, decide whether to close the study with these results. No further training started.
