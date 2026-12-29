# Phase 12 · Do the frozen signals predict their own outcomes?

**Phase 10 substantially overvalued holding green under its own policy. Keep Phase 8 as the benchmark.** The problem survived removing the older continuation policy used in Phase 11. The new data also change the interpretation of the endpoint estimate. It increased the magnitude of paired errors but sometimes improved the action ranking. Removing it outright is unsupported.

## The actual decision

Each column covers 120 matched interventions. The two versions visited their own states on the same demand traces. All 480 learned-policy simulations and 48 baseline simulations cleared without collision samples or teleports. The two additional parity runs matched 322 trips and 3,198 signal observations.

| At the original decision | Phase 8 | Phase 10 |
|---|---:|---:|
| Predicted return, hold | −438.71 | −54.10 |
| Realized return, hold | −454.85 | −498.25 |
| Predicted return, switch | −434.35 | −106.87 |
| Realized return, switch | −453.59 | −496.32 |
| Predicted switch advantage | +4.35 | −52.78 |
| Realized switch advantage | +1.26 | +1.93 |
| Mean absolute error in switch advantage | 5.78 | 54.93 |
| Switched / switch earned more reward | 98 / 87 | 7 / 58 |
| Chose the higher-return action | 89/120 | 61/120 |
| Chose the lower-delay action | 71/120 | 49/120 |
| Held when switching reduced delay | 9 | 67 |
| Mean extra delay versus better branch, s per vehicle | 5.18 | 29.80 |

The average error in switch advantage was +3.09 [0.35, 5.77] for Phase 8 and −54.71 [−66.67, −43.61] for Phase 10. Phase 10's bias was negative for every seed and both target periods (−51.66 and −57.76). Its estimates understated costs for both actions, especially holding. The rank correlations of predicted versus realized action gaps were +0.33 and −0.09.

The initial networks picked the higher-return action in 74.2% [59.2, 90.0] and 50.8% [33.3, 68.3] respectively. For trip delay those rates were 59.2% [39.2, 79.2] and 40.8% [27.5, 54.2]. The always-switch comparison on these particular branches would get 87 and 58 reward rankings right, just two and three fewer than the networks. That comparison changes only the intervention action. It is different from running a timer throughout. Realized reward and trip delay favored the same action in 86 and 88 pairs. Reward alignment is a separate limitation.

### Where decisions failed

| Traffic | Phase 8 reward / delay correct | Phase 10 reward / delay correct | Phase 8 / 10 gap MAE |
|---|---:|---:|---:|
| Light | 31 / 24 | 23 / 18 | 0.87 / 1.66 |
| Directional | 26 / 19 | 23 / 13 | 8.12 / 45.09 |
| Surge | 32 / 28 | 15 / 18 | 8.36 / 118.02 |

Each cell uses 40 pairs. Phase 10 chose hold at all 80 directional and surge interventions. Switching earned more reward in 42 of them. With target copies every 250 versus 1,000 updates, Phase 8 chose the higher reward in 47 versus 42 of 60 pairs. Phase 10 did so in 32 versus 29. Across seeds, counts out of 24 ranged from 13 to 20 for Phase 8 and 9 to 15 for Phase 10. Several policies produced identical outcomes. Distinct combinations of trace, intervention time, realized gap and delay difference numbered 63 and 116 respectively. Treating every pair as independent would overstate precision.

On surge trace 2125 at J1, Phase 10 seed 11 with 250-update copies predicted −199.09 for holding and −322.44 for switching. The realized returns were −1,395.32 and −1,354.90. Switching once lowered mean trip delay from 1,233.44 to 1,037.36 seconds per scheduled vehicle. This illustrates one failure. It is not the average effect.

## Does estimating the remaining return help?

| Endpoint diagnostic | Phase 8 | Phase 10 |
|---|---:|---:|
| Mean predicted remaining return at endpoint | −488.84 | −63.74 |
| Mean realized remaining return at endpoint | −567.66 | −603.02 |
| Absolute endpoint MAE over 240 branches | 141.98 | 542.09 |
| Mean predicted discounted tail gap | +2.30 | −12.98 |
| Mean realized discounted tail gap | −0.76 | −6.02 |
| Tail gap MAE with zero prediction | 4.35 | 10.46 |
| Tail gap MAE with saved target network | 12.30 | 14.67 |
| Tail gap MAE with current online network | 13.14 | 16.43 |
| Prefix alone, correct reward rankings | 85 | 79 |
| Prefix plus target, correct reward rankings | 86 | 87 |
| Prefix alone, correct delay rankings | 67 | 73 |
| Prefix plus target, correct delay rankings | 60 | 63 |

Adding the endpoint estimate increased paired gap MAE by 7.95 [2.38, 15.28] and 4.21 [−0.20, 8.58]. It flipped 53 and 52 reward rankings, with net gains of one and eight. The changes in reward accuracy were +0.8 percentage points [−25.0, +30.0] and +6.7 [−16.7, +30.8]. Substituting online values raised the point error by 0.84 [−0.12, 1.86] and 1.75 [−0.36, 3.78]. Target lag alone does not explain the error.

Absolute prediction and action ranking answer different questions. Adding the bootstrap reduced absolute total-return MAE from 294.50 to 73.78 and from 325.50 to 292.53. The difficulty is estimating the much smaller difference between actions. In Phase 11 the older policy continued both branches and interventions were drawn from selected holds. That study used a 600-second reference. Changes in continuation, selection, traffic and outcome horizon prevent attributing the difference between studies solely to the policy.

The two branches had unequal endpoint times in 118 Phase 8 and 115 Phase 10 pairs. Discounted gap error equals the mean endpoint error times the discount difference plus the mean discount times the endpoint error difference. In those unequal pairs the two components averaged 0.75 and 12.31 in absolute value for Phase 8 and 9.17 and 20.29 for Phase 10. Components can cancel. Only two and five pairs had exactly equal times, too few for an equal-duration conclusion.

## Traffic benchmarks

Mean time loss plus departure delay in seconds per scheduled vehicle. Each learned cell averages all five seeds across four traces. Each baseline uses the same four traces once.

| Controller | Light | Directional | Surge |
|---|---:|---:|---:|
| Phase 8, 250 | 34.24 | 696.97 | 1094.67 |
| Phase 8, 1000 | 37.31 | 738.40 | 1117.08 |
| Phase 10, 250 | 44.87 | 734.65 | 1124.14 |
| Phase 10, 1000 | 47.01 | 737.60 | 1111.75 |
| Fixed 30 | 31.18 | 703.27 | 1068.42 |
| Fixed 42 | 35.36 | 731.36 | 1016.93 |
| Actuated | 36.08 | 581.93 | 1014.60 |
| Pressure | 31.37 | 461.87 | 1112.12 |

Phase 8 with period 250 was 6.30 seconds faster than fixed 30 under directional demand [−25.58, +2.59 for learned minus fixed]. This does not establish a general advantage. Under surge, Phase 10 reached the 60-second limit on 93–97% of greens and had worst-origin mean delays of 1,812–1,836 seconds. The accompanying service tables retain stopped time, p95 delay and queue, worst-origin means, horizon completion and paired intervals against each baseline. Clearance here does not erase the failures on previous traces.

## Protocol

Fresh SUMO validation demand 2120–2131 was generated once per trace and reused byte-for-byte across models and controls. Each regime has four traces covering J1 and J2 and both phase 0 and phase 2. At the specified junction we took the first free decision at age 30 in the assigned phase starting at or after second 450 or 750. The selection rule did not condition on the greedy action or queues. Every trace had an initially empty network, 1,500 seconds of demand, identical signal rules and a 6,000-second clearance cap.

Each model controlled both junctions greedily from the start with exploration disabled. One simulation held for one second, and the paired simulation requested a switch at the same state, giving a 33-second interval through yellow and minimum green. Both junctions then continued greedily under the same checkpoint until clearance or the cap. The audit checks the pre-action signal and queue histories, input vector, phase, action times, paired configuration, route hashes, checkpoint hashes and logged free choices. The two branches share the same history within a pair. Different models can reach different states and times on a given demand trace. This is a comparison of the states they visit, with no direct cross-model matching of states.

We included both target-copy schedules (250 and 1,000 updates) and all five seeds (11, 23, 37, 53, 71) for each vintage. There are 120 action pairs per vintage. One member of each pair executes the uninterrupted greedy policy. Those 240 simulations plus 48 baseline simulations supply the traffic comparison. The other 240 simulations test the alternative action. Fixed 42 is the native SUMO diagnostic. Safety and service outcomes are reported separately from the training objective. A timeout counts as a failure. Any incomplete group has no mean delay score. A pair with either branch unfinished is excluded from through-clearance return scoring. Exact ties in the realized gap are excluded from sign accuracy. Predicted ties choose hold.

## What the estimates mean

Each second earns minus the number of halted plus pending vehicles divided by 100. Rewards are discounted by 0.995 per second. A less negative value is better. These units differ from trip delay. For each action the audit computes the following quantities.

- **Initial Q** is the online network prediction before the action. Its larger value determines what the controller actually does.
- **Prefix** is the realized discounted return to the first free decision at or beyond 120 seconds. It may end early on true completion. The next endpoint can occur at a different time on the two branches.
- **Tail** is all subsequent realized reward through clearance discounted back to the original decision. The realized total is prefix plus tail.
- **Bootstrap** is the discounted target-network estimate at that endpoint, using the online greedy action. Adding it to the prefix gives the reconstructed Double DQN target. We repeat the calculation with the online value to check sensitivity to target lag. Both vintages are scored at a common long horizon. This does not reproduce Phase 10's exploratory replay distribution. Greedy continuations contain no intermediate disagreements to cut.

The prediction comparison uses switch minus hold gaps. Positive favors switching. For delay, a negative gap favors switching. Endpoint calibration measures the remaining return from the endpoint itself, before discounting back. Mean absolute error (MAE) on the paired tail gap equals MAE on the reconstructed total gap because the common observed prefix cancels from the prediction error. A zero predicted tail gap is a diagnostic control, not a prescription to train with a zero bootstrap.

Sign agreement with the full return partly reflects overlapping prefix rewards. The separate tail errors and whole-trip delay checks help interpret it. The prefix and reconstructed estimates require future observations and cannot serve as direct action choices at the original state. Intervals use 5,000 crossed bootstrap draws resampling five seeds and four traces per regime, retaining both target periods within a cell. These are exploratory intervals with few distinct demand traces. Phase and junction effects are linked to trace assignment, and the results say nothing about deployment safety.

## Recommended next experiment

Before a training run, audit **when the hold bias first appears**. Rescore a fixed development state bank with the archived episode 15, 20, 25 and 30 checkpoints. Track hold and switch values separately, compare them to the frozen final-policy branch returns as a common diagnostic, and inspect reward and replay support by action, phase and congestion. Earlier checkpoints have different continuations, so use their predictions only to trace drift. If re-evaluating them, collect their own continuations as well. A subsequent training ablation should test one suspected cause at a time. This study does not justify deleting the bootstrap or increasing training length.

## Reproduction

See the project README for commands. Simulation took 435.92 seconds of wall time with six workers. The audit took 39.97 seconds and checked 768,064 logged action records including the interventions. Python 3.12.16, SUMO 1.22.0, PyTorch 2.9.1+cpu. The suite passed 71 tests. The original 116 files and all 20 model pairs were checked by hash. No optimizer steps, new weights or final test traffic were used. Raw SUMO logs are in runs/phase12-_ls4rr_5 and the derived data in runs/analysis12-qv3yxykq.
