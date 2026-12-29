# Phase 48 — Five-seed training and validation

**Retain Agent B as the learned reference.** The redesign learned some traffic sensitivity but missed both objectives. It raised average delay in all three regimes and increased directional delay on both J1 secondary approaches for every seed. No controller was promoted.

## Matched outcomes

All 168 validation simulations completed. Mean trip timeLoss plus departure delay in seconds per scheduled vehicle, averaged equally over four traces per regime and five seeds for learned policies. Lower is better.

| Controller | Light | Directional | Surge |
|---|---:|---:|---:|
| Phase 48 | 35.30 | 783.65 | 1118.92 |
| Agent B | 34.36 | 678.61 | 1079.21 |
| Fixed 30 | **29.62** | 729.62 | 1084.98 |
| Fixed 42 | 34.87 | 759.48 | **1067.09** |
| Actuated | 36.02 | 618.63 | 1131.50 |
| Max Pressure | 30.08 | **483.63** | 1256.70 |

The directional panel includes all four traces. The earlier Phase 41 table used three shared completions because another arm failed. All B and baseline signal histories, queue histories and trip records reproduced their archived counterparts.

| Regime | New minus B, 95% interval | p95 delay, new / B | Stopped s, new / B | 1,500 s completion %, new / B | p95 queue, new / B |
|---|---:|---:|---:|---:|---:|
| Light | +0.94 [−0.77, 3.22] | 80.61 / 78.57 | 21.15 / 20.29 | 95.97 / 95.94 | 10.80 / 10.10 |
| Directional | +105.04 [12.66, 190.77] | 1991.85 / 1816.17 | 218.37 / 203.23 | 49.77 / 53.72 | 119.25 / 113.50 |
| Surge | +39.71 [−17.58, 96.76] | 2368.73 / 2249.78 | 225.07 / 214.20 | 37.49 / 38.59 | 167.25 / 159.20 |

Paired percentile intervals use 5,000 crossed resamples of model seeds and traffic traces. Fixed policies run once per trace and retain that value across seed rows. Four traces per regime provide limited independent evidence. These are exploratory development comparisons with no multiplicity correction. Light and surge differences remain uncertain.

## Who waited longer?

Changes in directional trip delay relative to B, grouped by origin. Delays include downstream travel.

| Origin | Mean change, 95% interval | p95 change | Seeds with higher mean |
|---|---:|---:|---:|
| E0 main | +156.28 [29.92, 288.18] | +266.90 | 4/5 |
| −E2 | +35.62 [11.39, 61.18] | +100.88 | 5/5 |
| −E3 | +26.52 [7.69, 47.06] | +72.82 | 5/5 |
| −E4 | −45.76 [−175.63, 119.94] | −6.51 | 1/5 |
| −E5 | −66.74 [−220.05, 105.65] | −52.60 | 1/5 |
| −E6 | +132.70 [−43.54, 308.84] | +199.14 | 4/5 |

At J1, side-road mean changes in light traffic were +1.55 and +0.68 s, and in surge +80.61 and +63.40 s. All four corresponding intervals span zero. Full origin means, tails, entry waits, completion, censored burden and pairwise comparisons against every baseline are in summary.csv and paired.csv.

## Did training change the policy?

On the same 7,926 validation decisions visited by the new policies, compare greedy choices within each seed and regime at equal junction, phase and peer phase and age. Different recorded traffic states produced different choices in 1.04% of matched pairs at initialization, 11.99% after training and 23.44% for B projected onto its original features. These descriptive pairs overlap. The new agents chose 0, 5, 10 and 15 extra seconds 673, 422, 3,650 and 3,181 times. Long extensions represented 86.2% of decisions.

For 4,215 states, exchange stopped load between external green and red lanes with at least five vehicles' difference, moving trend and queue history with the load and recomputing pressure. The new network extended longer in 155 cases when green was busier, shorter in 105, unchanged otherwise. B changed 926 times (514 longer, 412 shorter). Moving one estimated green arrival between the nearest and furthest bins changed only 16 of 6,086 decisions (3 longer for nearer, 13 shorter). B cannot observe that distinction. These synthetic probes isolate prediction changes. They do not prove physical feasibility or traffic effects. The joint redesign cannot identify which component caused the regression.

| Seed | Exploratory / training decisions | Light Δ | Directional Δ | Surge Δ | Busier green longer / shorter |
|---|---:|---:|---:|---:|---:|
| 11 | 1903 / 4177 | −0.33 | −53.61 | +90.12 | 68 / 2 |
| 23 | 1885 / 4165 | +1.50 | +234.45 | +16.93 | 3 / 67 |
| 37 | 1942 / 4303 | +1.72 | +60.02 | −31.43 | 48 / 4 |
| 53 | 1951 / 4157 | +2.31 | +154.46 | +94.32 | 30 / 20 |
| 71 | 2005 / 4376 | −0.50 | +129.87 | +28.60 | 6 / 12 |

## Protocol and evidence

Phase 47 design at 9a04f51. Five fresh seeds, 30 matched training episodes each (1100–1129), frozen validation 2600–2611, SUMO seed trace + 10000. No warm-up, 1,500 s demand, 6,000 s cap, 3 s yellow, 30–60 s green. CPU campaign took 342.06 s with five workers including parity. Each learner used 1,920 updates, batch 64, nine scheduled target copies and exploration decaying from 1 to 0.1. All 20 snapshots at episodes 0, 10, 20 and 30 verified. The audit checked weight continuity, reconstructed rewards, actual durations, input hashes, frozen greedy actions and vehicle accounting.

One of 150 training episodes failed. Seed 71 on directional trace 1107 reached the cap with 676 unfinished, 482 still waiting for entry. Its terminal penalty and censored burden were retained. No collision samples or teleports in 318 runs. All 224 tests and 116 legacy hash checks passed. Final test demand stayed sealed. See the experiment history for commands.

**Next decision.** Stop scaling this version. For a single follow-up comparison, keep B's network and reward as the control and add only a pressure-guided action preference, with explicit per-road fairness and failure checks. Require evidence of reduced directional delay without worsening either side before considering a larger campaign. No further training was started.
