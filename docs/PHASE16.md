# Phase 16 · Can these observations and rewards support good decisions?

**The current network can express max-pressure exactly on the audited states. The replay and reward give it weak evidence for choosing the lower-delay action.** The state omits information relevant to network-wide costs. We found neither an architectural barrier to pressure control nor evidence that a uniquely optimal decision can be recovered from every local observation.

No training, optimizer steps or weight changes to the archived agents. All 30 Phase 15 junction networks were frozen at 750 updates. We used the original 25,226 replay entries across five seeds and two junctions, the 180 Phase 15 validation simulations, 180 new alternative branches and 60 new simulations on a separate validation panel. Every one of the 420 scored trajectories cleared with zero collision samples or teleports. The two parity checks also passed. All traffic was development traffic. The final test band stayed sealed.

## What counts as a correct decision?

The primary comparison is the smaller mean SUMO time loss plus departure delay per scheduled vehicle through clearance. Holding or switching is changed once at green age 30. A hold leads to another free decision after one second and a switch after 33. The continuation policy is fixed within a pair, though its later actions respond to the changed traffic. This estimates a one-decision effect under that continuation, not a global optimum. All sign comparisons use switch minus hold. Lower delay and higher return are desirable.

- **Agent continuation.** At the scheduled Phase 12 anchor on traces 2120–2131 we replayed every frozen A, C and D trajectory with one decision reversed, then the original agents resumed. Each arm has 60 pairs. We scored the action max-pressure would have selected at that same state too. This is a one-decision substitution.
- **Common pressure continuation.** On 12 new traces 2140–2151 we ran pressure from the start. In four separate replays of each trace we reversed the first eligible decision at one junction and phase after a prespecified start. Both junctions and both green phases were balanced across start times 400, 600, 800 and 1,000 seconds and three demand regimes. Each of the 48 pairs has the same pre-action history. We scored all five seeds of each frozen arm on those 48 states. Each arm therefore has 240 predictions on 48 outcome pairs. The shared natural run is used four times.

All comparisons verified the pre-action signal and queue histories, local state, legal choice, initial durations, policy identity, demand and simulator settings. Discounted rewards were reconstructed from per-second halted plus scheduled but pending vehicles, divided by −100. The interval sums matched through clearance. The nominal controller limits were 30–60 seconds of green, a three-second yellow, 1,500 seconds of demand and a 6,000-second clearance cap.

## Decisions versus max-pressure

| Continuation | Agent | Lower-delay choice by agent | By pressure at same state | Mean extra seconds per vehicle, agent / pressure |
|---|---|---:|---:|---:|
| A resumes | A | 35/60 | 39/60 | 11.87 / 8.55 |
| C resumes | C | 35/60 | 39/60 | 11.87 / 8.55 |
| D resumes | D | 35/60 | 40/60 | 19.08 / 7.12 |
| Pressure resumes | A | 123/240 | 22/48 | 9.53 / 7.73 |
| Pressure resumes | C | 123/240 | 22/48 | 9.53 / 7.73 |
| Pressure resumes | D | 123/240 | 22/48 | 10.04 / 7.73 |

Extra delay compares the chosen action with the better branch of that pair, counting zero when correct. On the common panel the agents got slightly more signs right, but their errors were more costly on average. Always switching got 27/48 right and always holding got 21/48. The actuated rule got 23/48. Pressure itself is an imperfect reference. A local queue rule need not optimize a finite whole-trip objective.

On the common panel, A and C agreed with pressure on 147/240 predictions and D on 133/240. Spearman correlations of the learned switch advantage with pressure advantage were +0.11, +0.12 and +0.08. Correlations with the realized discounted reward gap were −0.06, −0.07 and −0.06. The learned rankings show very little connection with either signal. These pooled correlations mix varying seeds and junctions.

The estimated accuracy difference of agent minus pressure on the agent-continuation panel was −6.7 percentage points for A and C [−26.7, +13.3] and −8.3 for D [−25.0, +10.0]. On the common panel the difference was +5.4 points for each arm, with intervals crossing zero. Intervals use 5,000 paired trace bootstrap samples, resampling four traces per regime, holding the trained seeds fixed. The 180 own-policy pairs contain just 49 distinct combinations of trace, light, intervention time, phase and realized delay and reward gaps. Collapsing those repeats gives pressure 33/49 correct, current reward 35/49 and undiscounted costs 48/49. These are exploratory results.

### Whole-policy comparison

Phase 15's matched through-clearance results below provide context for the one-decision tests. Each learned cell averages five seeds and four traces. Baselines use four traces per regime. All cleared. These results were reused from the same archived simulation grid, not rerun or combined with the fresh panel.

| Mean delay in seconds | Light | Directional | Surge |
|---|---:|---:|---:|
| A | 37.29 | 710.38 | 1081.44 |
| C | 37.29 | 710.38 | 1084.59 |
| D | 39.04 | 724.55 | 1116.64 |
| Max-pressure | 31.37 | 461.87 | 1112.12 |
| Actuated | 36.08 | 581.93 | 1014.60 |
| Fixed 30 | 31.18 | 703.27 | 1068.42 |
| Fixed 42 diagnostic | 35.36 | 731.36 | 1016.93 |

Max-pressure was much stronger on directional traffic. A and C had lower mean surge delay than pressure but still trailed the actuated baseline. The archived service and baseline tables include completion, tails, stopped time, worst-origin means, timing and paired uncertainty.

## What the 15 inputs can express

Each of four lanes contributes halted count, vehicle count and mean downstream queue. The final three inputs give the active green and elapsed green age. Summing halted minus mean downstream queue by phase gives pressure. Selecting the difference according to the active phase produces the switch rule.

We constructed a separate 15–128–128–2 network analytically, without fitting. Two gated ReLU units compute the positive rival-minus-current pressure for the active phase. The construction works in thirds of vehicles, uses a half-unit buffer for ties and chooses hold on a tie. Its actions matched the original rule on all 25,226 replay entries and 228 paired starting observations. This establishes representational capacity for this topology and rule. It does not show that temporal-difference learning will discover the rule.

The global reward cannot be read from those local inputs. Within each seed and junction, 397 distinct observations appeared more than once at exactly the same green phase and age. In 307 the other junction's halted count differed across visits. In 211 the number waiting to enter differed. At least one hidden quantity differed in 322/397. Of 126 repeated observation groups with the same one-second action, 100 produced different immediate costs. The latter can also reflect transitions and arrivals. These findings do not imply that every repeated state needs opposite actions.

## Does replay contain useful comparisons?

Only 223 of 24,594 distinct observations within a seed and junction had both actions represented. Global action counts were fairly balanced in Phase 15. Local coverage is a different question.

We required identical seed, junction, phase and green age. Distance is the sum of absolute differences in the four lanes' halted counts, vehicle totals and sums of three downstream queues. A unit is one count in one feature. Counts overlap, so a four-unit distance does not mean four unique vehicles. These are sensitivity thresholds, not physical equivalence.

| Replay contains both actions | Exact | Within 4 count units | Within 12 |
|---|---:|---:|---:|
| Common pressure panel, 48 states × 5 replay buffers | 0/240 | 44/240 | 117/240 |
| Light | 0/80 | 44/80 | 79/80 |
| Directional | 0/80 | 0/80 | 31/80 |
| Surge | 0/80 | 0/80 | 7/80 |
| Agent-continuation panel | 0/180 | 30/180 | 81/180 |

The absence of exact duplicates alone is expected in a high-dimensional observation space. The important pattern is that even the wider neighborhood rarely covered both actions in surge. This cannot prove a network cannot generalize. It explains why global balance alone is insufficient evidence of decision support.

In the 15 random warm-up episodes we grouped age-30 starts by seed, junction, episode, phase and queue imbalance. We retained groups with at least two observations per action. Red-heavy means at least five more halted vehicles on red, green-heavy the reverse. The mean 120-second prefix switch advantage was +8.49 across 193 red-heavy groups and +8.08 across 65 green-heavy groups. The mean pressure advantages were +21.65 and −17.34 respectively. In those groups even the sign of the average reward contrast did not distinguish the two traffic directions. These are noisy equal-group averages of observed prefix returns, excluding bootstrap, with unmatched details and overlapping windows. They are not paired treatment effects.

## Is the reward pointing in the right direction?

| Retrospective scoring rule | Agent continuations | Common pressure continuation |
|---|---:|---:|
| First controllable interval | 81/180 | 21/48 |
| Equal first 120 seconds | 77/180 | 27/48 |
| Equal first 240 seconds | 93/180 | 26/48 |
| Current discount 0.995 per second through clearance | 122/180 | 28/48 |
| Same costs without time discount through clearance | 174/180 | 43/48 |

These are agreements with the lower-delay branch. The current discount gives a cost 600 seconds later about 5% of its initial weight. On surge trace 2148, J1 at second 1,055, switching reduced trip delay by 127.65 seconds per scheduled vehicle. Discounted return favored holding by 2.37 reward units. Undiscounted cost favored switching. Scoring the entire realized future uses hindsight. It cannot be an online action selector. A training discount of one would change target magnitude, horizon dependence and optimization stability.

## Recommendation

Keep the current architecture and archived reference weights. The first experiment to isolate is a better replay collection strategy with matched hold and switch experience under congestion. Compare it to the old replay at fixed update count, initial weights and reward. Separately test a longer effective reward horizon and the value of remote queues, pending demand and time remaining. Use fresh development traces, paired delay, completion and service fairness. Retain pressure as a comparator. Do not treat imitation accuracy alone as the objective.

No further training was run. See README.md for commands. Evidence includes full paired outcomes, frozen decisions, per-seed replay neighborhoods, hidden-state ranges, warm-up comparisons and uncertainty. All 92 tests passed. SUMO 1.22.0, Python 3.12.16 and CPU PyTorch 2.9.1. The pressure and opposite-action simulations took 94.30 and 180.00 seconds of wall time respectively. A connection retry on the first parity fixture recovered successfully. Original project hashes were verified. The final test split stayed sealed.
