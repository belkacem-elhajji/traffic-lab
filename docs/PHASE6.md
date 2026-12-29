# Phase 6 · Controlled target-copy pilot

**Neither interval solved excessive green holding.** Copying every 250 optimizer updates reduced forced releases in light traffic, but two of its directional runs stalled. The 1,000-update models completed all 60 validation simulations. In heavy traffic both schedules held green until the 60-second limit in more than 95% of completed greens. Keep the existing baselines. Do not select a winner from this pilot.

## Matched validation

Mean trip delay in seconds is SUMO time loss plus departure delay per scheduled vehicle. Each cell averages four traces equally, with five model seeds for learned policies. An incomplete cell has no delay score. The arrival columns include all scheduled vehicles at 1,500 seconds, even those awaiting insertion.

| Policy | Light delay | Directional delay | Surge delay | Light arrived | Directional arrived | Surge arrived | Runs cleared |
|---|---:|---:|---:|---:|---:|---:|---:|
| Fixed 42 s | 36.65 | 744.12 | 1046.16 | 92.49% | 51.31% | 38.89% | 12/12 |
| Actuated | 35.53 | 619.06 | 1186.08 | 94.02% | 53.26% | 36.35% | 12/12 |
| Pressure | 30.35 | 461.83 | incomplete | 94.89% | 60.43% | 35.27% | 11/12 |
| Copy every 250 | 45.49 | incomplete | 1149.17 | 93.42% | 49.45% | 37.02% | 58/60 |
| Copy every 1,000 | 46.89 | 776.53 | 1452.04 | 93.59% | 49.21% | 32.81% | 60/60 |

The 250-update arm left 447 of 976 vehicles unfinished on directional trace 2007 for each of seeds 23 and 53. Pressure left 914 of 1,538 unfinished on surge 2002. All three reached the same 6,000-second cap. There were no recorded collisions or teleports. The 36 baseline reruns reproduced Phase 5 delay where available, completion and failures. The pressure failure and both learned failures rule out a full-suite delay ranking.

For light traffic, the paired mean delay difference (250 minus 1,000) was −1.40 s, with an exploratory 95% interval of −3.08 to +0.48 s. Both lagged all three baselines. Worst-origin mean delay was 55.12 and 57.58 s respectively, versus 42.40 s fixed. The 250 arm improved surge completion at 1,500 s by 4.21 percentage points (+0.28 to +7.90) over the 1,000 arm. The directional difference was +0.25 points (−2.63 to +2.35). These are estimates on development traffic previously used in Phase 5. The intervals use 5,000 crossed bootstrap samples of paired training seeds and paired demand traces within each regime. Only four traces underpin each regime. Delay effects are withheld for any regime with incomplete runs.

## Why the signals kept holding

| Traffic | Greens reaching 60 s, 250 | Greens reaching 60 s, 1,000 | Difference in percentage points, 95% interval |
|---|---:|---:|---:|
| Light | 75.40% | 89.91% | −14.51 [−17.73, −11.57] |
| Directional | 95.68% | 97.74% | −2.06 [−3.25, −0.87] |
| Surge | 95.55% | 98.16% | −2.62 [−3.78, −1.31] |

Forced release rates average per-run fractions of completed greens over the full simulation, including clearance. The pressure baseline reached 60 s on 34.85% of directional greens and 10.14% of surge greens. Even when red approaches had at least five more halted vehicles than green approaches, learned controllers chose hold in at least 99.98% of logged free decisions in each heavy regime. This diagnostic pools decisions and excludes censored open intervals. The queue imbalance is a sensitivity probe, not a rule that switching is always optimal.

For each matched seed, junction and trace, both policies were re-evaluated on the union of their logged decision observations. Only the green age input was changed, from 30 to 59 seconds. Out of 339,718 pooled observations per interval, 4,946 decisions flipped for 250 (1.46%) and 2,123 for 1,000 (0.62%). These are correlated, sometimes counterfactual states. They show weak action sensitivity to age on this sample, without proving a cause.

A plausible mechanism remains the difference in reward windows. A switch normally commits the agent to 33 seconds before another choice. Most holds cover one second. A forced release after a late hold can also span a long interval. With poorly estimated future costs, the immediate discounted cost of switching may dominate. More frequent copies alone did not remove the preference.

## Protocol and evidence

- Base seeds 11, 23, 37, 53 and 71 with J2 using base + 1. Each started from freshly initialized weights. For each seed, episodes 1–15 collected a shared random replay buffer without optimization. Both arms restored that exact checkpoint. Their full signal traces matched through episodes 16 and 17 before different target copies could influence behavior.
- Both arms used the same 15 further traces in the same order, 150 optimizer steps per junction after each rollout, 2,250 steps per agent, batch 128, Adam at 0.0003, per-second discount 0.995 and unchanged Phase 4 features, cost and timing rules. Actual target loads were checked against online tensors. Each of ten agents per arm made nine copies at 250 or two at 1,000, excluding initialization. All 225 training simulations cleared. Decision counts and elapsed time naturally varied with traffic.
- The optimizer budget was fixed by episode to prevent policies that hold longer from earning more updates. The common exploration probability fell linearly from 0.80 at episode 16 to 0.05 at episode 28 and remained there. Random draws used separate matched streams by episode, seed and light. The shared prefix used 24,239 random draws out of 24,239 choices. Thereafter the random branch ran 18,918/82,826 times (250) and 19,096/84,470 (1,000). In episode 30 these counts were 737/15,063 and 735/15,050. Validation used zero exploration and frozen episode-30 models. The schedule and update timing changed from Phase 5 for both arms. Only the interval differs between Phase 6 arms.
- Traffic seeds 1000–1029 for training and 2000–2011 for validation, cycling light, directional and surge. SUMO seed equals demand seed + 10,000. Shared route hashes, inputs, settings, control constraints, warm-up, horizon and drain were verified. No final test data was generated.
- Python 3.12.16, SUMO 1.22.0, PyTorch 2.9.1+cpu. Five parallel workers with one PyTorch thread each. The combined training worker time was 1,071.94 s (17 min 52 s) against a 1,800 s ceiling. Slowest seed took 216.56 s. Total campaign wall time including parity and validation was 411.86 s. The initial native replay needed a connection retry but passed all parity checks. All 36 tests passed.
- See README.md for commands. The data archive includes learning.csv with actual target events and exploration, episodes.csv with individual outcomes, summary.csv, effects.csv, age.csv, the frozen plan and completion record. Policies are for simulation only.

## Recommendation

Stop here. Before another campaign, check the Bellman targets on a tiny deterministic queue example with known action values. Then compare decision-time learning against an equal-time control formulation under matched constraints and optimizer budgets. Measure action gaps by green age and red queue imbalance, completion, worst-origin delay and forced releases. Keep failed traces in the evidence and reserve independent final traffic until model selection is complete.
