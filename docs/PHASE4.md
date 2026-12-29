# Phase 4 · Checkpoint analysis and Double DQN redesign

**Recommendation — initialize new networks for J1 and J2.** All four archived pairs can be read, but the new inputs and meaning of “hold” differ from the old ones. Reusing the weights directly would give the wrong interpretation to the features. Preserve them as historical evidence. No optimization or training was run.

## What the checkpoints establish

All 116 recorded originals matched their hashes. Only copies of nine known local checkpoints were loaded on CPU with weights_only=True. All matched 14 finite float32 tensors, 35,842 parameters, 13 inputs, three 128-unit linear layers with LayerNorm and LeakyReLU, and two outputs. The activation and forward order come from the archived source. The tensor shapes alone cannot identify the original implementation.

On the archived submission geometry SUMO returned J1 then J2. The source maps agent_0 to J1 and agent_1 to J2. The actual detector lists were e2_0 through e2_3 and e2_4 through e2_7 respectively, all 60 m long. Submission inputs in order are four clipped detector counts per metre, phase index, stopped fraction, mean speed ratio, step/1500, vehicle count/40, log(1 + mean of the last 100 vehicle waiting observations), then three zeros. Clip to [0,10] and divide by ten. The reconstruction sorts vehicle IDs for repeatability. The old set iteration could change the waiting-history boundary.

The other multi-agent source allocates four inputs plus six features on sumo2, or four inputs plus four outputs and six features on sumo3. Neither 10 nor 14 fits these 13-wide files. The single-junction model also has 13 inputs and was checked separately on a zero vector. A matching width does not prove a shared task. No saved training identifier links a pair to the report.

### Shadow predictions on the same traffic

Each network saw 1,500 reconstructed observations on the passive seed-42 replay. There were 429 seconds per junction when both actions were legal under the new rules. Counts show greedy switch requests on those seconds, requests during yellow across the entire replay, and how often the greedy action changed when only the four density inputs were zeroed. The ablation is a sensitivity check, not a realistic alternative traffic state.

| Pair | J1 switches / 429 | J2 switches / 429 | Yellow requests J1 / J2 | Density flips J1 / J2 |
|---|---:|---:|---:|---:|
| models | 45 | 26 | 36 / 9 | 175 / 178 |
| models2 | 106 | 79 | 56 / 25 | 415 / 258 |
| models3 | 50 | 27 | 26 / 13 | 164 / 50 |
| models4 | 186 | 23 | 49 / 32 | 322 / 238 |

Every network reacted to density somewhere. The fourth pair had the largest difference between junctions, which also experienced different traffic. There is no basis to choose a winner. Predictions never controlled SUMO. Historically zero left the native timer running, and one could jump to the opposite green if the request-based counter allowed it. Yellow requests were ignored. We did not reproduce unsafe jumps or claim to recover historical trajectories.

## New agent contract

- Two independent CPU networks share a network-wide reward. Each uses 15 → 128 → 128 → 2 with ReLU hidden layers. The first experiment omits coordination messages. Partial observability and a moving teammate remain limitations.
- Each junction orders incoming lanes by phase 0 then 2, then lexically. J1 uses −E2_0, −E3_0, −E1_0, E0_0. J2 uses −E4_0, −E5_0, −E6_0, E1_0. For each lane use halted count, vehicle count and mean halted count on its three exits, each divided by 40 without clipping. Append the two green indicators and (age − 30)/30. The exit average assumes equal turns.
- Mask by construction. The network chooses hold or switch only at green ages 30 through 59. Before 30, during three seconds of yellow and at mandatory release at 60, the controller owns the transition. A hold actively maintains green. Only decisions with two legal options enter replay or the next-state maximum.
- Per second, reward is −(halted vehicles on eight incoming lanes + vehicles scheduled but still waiting to enter)/100. Both agents see the cost, including compulsory intervals. A standing queue accumulates cost. There is no detector-presence bonus. This proxy omits moving delays and explicit fairness penalties. Evaluate with the separate Phase 3 trip, origin and queue metrics.
- Each transition lasts until the next free choice. Accumulate discounted per-second rewards and bootstrap with 0.995 raised to the elapsed seconds. The online network selects the next action and the target evaluates it. Completion removes the bootstrap. At a time cap, keep resolved transitions with their successors, censor and count the unfinished interval and fail the run for evaluation. Never mark truncation as successful completion.
- Proposed learning settings are Adam at 0.0003, Huber loss, gradient norm cap 10, uniform replay capacity 100,000 per agent, warm-up 2,048 decisions, batch 128, one update per four new decisions and a hard target copy every 1,000 updates. No simultaneous soft update. Plan linear epsilon 1.0 to 0.05 over 20,000 free decisions per agent, zero during evaluation. These values are starting assumptions.

## Preflight and proposed next step

Python 3.12.16, SUMO 1.22.0, PyTorch 2.9.1+cpu, NumPy 2.3.5. CUDA unavailable in this installation. All 25 tests passed. Scripted actions routed through the new adapter reproduced 322 trips, 3,198 signal observations and the queue trace. The separate frozen initialization with seeds 11 and 12 completed all trips with 48 and 750 decisions, no collisions or teleports and zero updates. The asymmetry demonstrates why decision counts must be tracked separately. Both the shadow report and frozen signal trace repeated byte for byte.

Before any campaign, implement the training driver, exploration schedule, split-specific generation, resumable checkpoints and a short optimizer smoke test when authorized. Preserve Phase 3's 6,000-second cap and failure rules. Freeze checkpoints for validation. Leave final test traffic sealed.

Proposed initial budget — five base seeds 11, 23, 37, 53 and 71 with J2 using base + 1. Start with 30 episodes each, balanced over 30 common training traces (1000–1029), then 12 common validation traces (2000–2011) per seed. The Phase 3 suite took 34.8 seconds for 36 simulations plus two checks with four workers. The frozen diagnostic took 1.66 seconds for one light simulation. Neither measures optimizer cost. Cap the first pilot at 30 CPU wall-clock minutes on one worker, checking throughput after the first three episodes. Report warm-up progress and update counts even if too few decisions occur to learn. This is a feasibility pilot only.

## Independent replay check

Across eight two-junction checkpoint files on the same passive replay, 542 of 2,906 predicted switches were in free decision windows. Another 2,118 were before 30 seconds of green and 246 during yellow. Thus 81.3% fell outside the redesigned controller's window. These are repeated predictions on one shared trace. They cannot establish how often the historical controller executed a change or what delay a checkpoint would achieve.

The new preflight reconstructs the reward independently using SUMO vehicle departure times and departure delays plus second-by-second queue logs. It checks each action, phase and age encoding, duration, discounted return, successor and terminal boundary against completed traces. All 910 scripted and 798 frozen random decisions matched. Each light accounted for every second after its initial mandatory 30 seconds. This check covers the integer-second diagnostic fixture. Optimizer behavior and learned performance remain untested.
