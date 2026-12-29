# Phase 5 · Five-seed Double DQN pilot

**Keep the baselines.** The five learned pairs did not establish an improvement. On light traffic every learned model had higher mean delay than fixed timing on each of four shared traces. Two incomplete validation runs prevent a full ranking. These are development results. No test cases were generated.

## Validation

| Demand | Fixed | Actuated | Pressure | Double DQN |
|---|---:|---:|---:|---:|
| Light mean delay (s) | 36.65 | 35.53 | 30.35 | 45.40 |
| Directional mean delay (s) | 744.12 | 619.06 | 461.83 | incomplete |
| Surge mean delay (s) | 1,046.16 | 1,186.08 | incomplete | 1,213.29 |
| Light arrived by 1,500 s | 92.5% | 94.0% | 94.9% | 93.2% |
| Directional arrived by 1,500 s | 51.3% | 53.3% | 60.4% | 50.1% |
| Surge arrived by 1,500 s | 38.9% | 36.3% | 35.3% | 36.4% |

Each baseline has four equally weighted traces per regime. Double DQN averages the five frozen pairs on those same traces. The primary metric is time loss plus departure delay per scheduled vehicle. Any incomplete policy group has no delay score. Horizon arrival rates include every scheduled vehicle.

Light traffic delay exceeded fixed by 8.75 seconds (exploratory 95% interval +6.91 to +10.58) and pressure by 15.05 seconds (+12.90 to +17.56). The worst origin mean was 56.28 seconds for Double DQN versus 42.40 for fixed. Directional completion by 1,500 seconds was 10.29 percentage points below pressure (−13.10 to −8.19). Intervals use 5,000 crossed bootstrap draws with replacement over training seeds and paired demand traces within regime, keeping each sampled trace common to every policy. Only four traces underpin each regime. See results/phase5 for episodes, agent statistics, validation summaries and paired effects.

## Failure accounting

| Stage | Controller | Demand | Unfinished / scheduled | Still on road | Awaiting entry | Last arrival (s) |
|---|---|---:|---:|---:|---:|---:|
| Training | Seed 11 | 1008 | 677 / 1,483 | 191 | 486 | 2,408 |
| Validation | Pressure | 2002 | 914 / 1,538 | 193 | 721 | 2,187 |
| Validation | Seed 53 | 2007 | 447 / 976 | 99 | 348 | 2,105 |

All three hit the common 6,000-second cap with prolonged lack of arrivals. No monitored collisions or teleports occurred. The initial attempt stopped on the first timeout. The driver was corrected to retain a verified service timeout and continue, then restarted from identical fresh seeds. The abandoned prefix is excluded from counts. The failed training episode kept resolved decisions and censored one open interval per junction. No changes were made to demand, scoring or timing to clear these cases.

## What the pilot tested

Five independently initialized pairs, base seeds 11, 23, 37, 53 and 71 with J2 using base + 1. Each trained on the same 30 traces (1000–1029, cycling light, directional, surge) and validated greedily on 12 unseen traces (2000–2011). SUMO seeds equal demand seed + 10000. No old weights were used. All 15 checkpoints were reloaded at episode boundaries 10, 20 and 30. Every final policy was checked against validation hashes. Single CPU worker, Python 3.12.16, SUMO 1.22.0, PyTorch 2.9.1+cpu. The completed campaign took 983.22 seconds including the parity gate and baselines, excluding the aborted attempt and reporting. Training reached episode 30 for all seeds by 581.9 seconds.

The schedule followed Phase 4. Each agent collected 5,339–5,786 resolved decisions and made 823–935 optimizer updates. All ten online networks changed. **No agent reached the first 1,000-update target copy.** Every target tensor still matched initialization. Exploration at the end of training was 72.5–74.6%, then zero for validation. This is a feasibility test of the pipeline, with too few updates to evaluate a mature Double DQN policy.

Of the greens that ended during learned validation, 683/1,213 light, 2,106/2,287 directional and 2,426/2,647 surge ended at the mandatory 60-second limit. The agent often held green until forced release. A switch spans at least 33 seconds before another choice, while a hold often spans one. With negative accumulated cost and a target still near initialization, this may favor holding early in learning. That mechanism is a hypothesis.

## Next experiment

Preserve these checkpoints and keep final test traffic sealed. Compare the current schedule with an earlier hard copy at 250 updates under the same decision budget, then measure performance after several target copies and lower exploration. Track forced releases, completion, worst origin delay and failure counts. Investigate the two stalled validation traces separately without tuning on them. Do not select a model by its best training episode.
