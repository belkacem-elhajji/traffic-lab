# Phase 8 · Does a 120-second return improve traffic control?

**The longer return reduced excessive holding and cleared both previously stalled runs. It did not establish adaptive control.** Five of ten learned pairs switched at every legal opportunity across all validation traces. A simple 30-second timer reproduced the exact phase and queue traces of 70 of 120 learned simulations. Keep the timer and the pressure controller as benchmarks before investing in more training.

## Paired validation

Mean trip delay in seconds includes SUMO time loss and departure delay. Each learned cell weights the same five seeds and four traces per regime equally. The number in each model label is the target-copy interval in optimizer updates.

| Controller | Light | Directional | Surge | Cleared |
|---|---:|---:|---:|---:|
| One decision, 250 | 45.49 | Incomplete | 1149.17 | 58/60 |
| 120 seconds, 250 | 32.71 | 706.71 | 1120.60 | 60/60 |
| One decision, 1000 | 46.89 | 776.53 | 1452.04 | 60/60 |
| 120 seconds, 1000 | 35.69 | 748.91 | 1144.89 | 60/60 |
| Fixed 42 seconds | 36.65 | 744.12 | 1046.16 | 12/12 |
| Actuated | 35.53 | 619.06 | 1186.08 | 12/12 |
| Pressure | 30.35 | 461.83 | Incomplete | 11/12 |
| Fixed 30 seconds, diagnostic | 30.18 | 704.94 | 1115.58 | 12/12 |

The original 250-update seeds 23 and 53 each left 447 vehicles unfinished on directional trace 2007. Both new policies cleared the trace. Pressure left 914 unfinished on surge 2002. Incomplete groups have no delay score and there is no complete-suite ranking. No teleports or collisions were detected in the matched learned runs.

### What changed within each target-copy schedule?

Estimated differences are multi-step minus one-step. Brackets give exploratory 95% crossed bootstrap intervals from 5,000 draws over training seeds and common traces within regime. Only four traces underpin each regime. The same development traffic informed the earlier diagnosis, so these estimates cannot replace independent confirmation.

| Traffic | Delay change at 250 (s) | Delay change at 1000 (s) | Arrival rate change at 250 / 1000 by 1,500 s (percentage points) |
|---|---:|---:|---:|
| Light | −12.78 [−17.05, −7.20] | −11.20 [−17.21, −4.35] | +0.11 / +0.05 |
| Directional | Incomplete control | −27.62 [−88.39, +25.66] | +2.83 / +1.31 |
| Surge | −28.57 [−153.90, +80.52] | −307.15 [−643.37, +28.41] | −0.39 / +3.59 |

The clearest mean-delay improvement was in light traffic. Heavy-traffic delay estimates remain uncertain. For directional demand at 250, the 1,500-second arrival fraction increased from 49.45% to 52.29% (+1.33 to +5.21 points in the paired interval). Pressure still achieved 60.43%. In surges, the worst-origin mean delay fell by 272 s at 250 and 625 s at 1000, with improvements in 19 of 20 pairs for each. The CSVs also include stopped time, p95 delay and network queue tails.

## Did the models adapt?

| Demand | Greens forced at 60 s, one → multi (250) | Greens forced at 60 s, one → multi (1000) |
|---|---:|---:|
| Light | 75.4% → 13.9% | 89.9% → 24.4% |
| Directional | 95.7% → 0.5% | 97.7% → 20.2% |
| Surge | 95.5% → 1.6% | 98.2% → 20.0% |

These are mean within-run fractions of completed greens. At 250 the mean green was 30.19 seconds in directional traffic and 30.55 in surges. The minimum legal green was 30 seconds. At age 59, only four of 1,847 logged multi-step choices switched voluntarily. Fewer forced releases mainly reflected earlier switching.

The additional fixed-30 diagnostic ran after noticing repeated trajectories. It used the identical traffic, simulator settings, three-second yellow and evaluation rules. Against the timer the learned models achieved lower delay in 7 runs, equal delay in 70 and higher delay in 43. The equal cases also matched all signal states and queues. At 250, seeds 23, 37 and 71 reproduced the timer on all 12 traces. At 1000, seeds 23 and 71 did so. The 1000-update models for seeds 11 and 53 always held at J1 during free choices. Averages therefore hide sharply different behaviors.

## Protocol and checks

- Reused the verified Phase 6 one-decision results as the matched control. No warm-up optimization had occurred. For both target periods each new pair restored the same episode-15 initialization, random state and 15 complete random trajectories as its control. Converted each replay in order, preserving episode boundaries. The first subsequent rollout matched the original signals and queues byte for byte for every pair before optimization.
- Base seeds 11, 23, 37, 53 and 71. J2 uses base + 1. Identical route files for training 1000–1029 and validation 2000–2011, identical SUMO seeds, 1,500 seconds of demand, empty initial network, 6,000-second cap. The simulator, inputs, controller, network architecture, reward, optimizer, batch size, exploration streams and target schedules were held fixed. Final test demand stayed sealed.
- For every free decision, accumulate discounted original interval rewards until the next free choice at or beyond 120 elapsed seconds. Bootstrap there using the online greedy action evaluated by the target with discount 0.995 raised to the full elapsed seconds. True terminal windows end early without a bootstrap. Unresolved windows at timeout are omitted and counted. All 150 new training simulations completed. No windows were censored. Of 81,078 post-warm-up windows, 2,937 ended early at true completion.
- Intermediate actions came from the recorded behavior policy without importance correction. This is a practical multi-step approximation and can bias off-policy estimates. About 88% of post-warm-up windows contained at least one intermediate random action. Exploration followed Phase 6 from 0.80 to 0.05, with zero at validation. Each junction received 150 updates after each of 15 learning episodes, 2,250 updates and nine or two verified target copies. Different policies generated different numbers of legal choices. The budget matched gradient updates and demand exposure, not the number of replay samples collected.
- All 46 tests passed. The audit checked raw intervals against SUMO, independently reconstructed multi-step windows, verified checkpoint continuity and matched frozen evaluation weights. Python 3.12.16, SUMO 1.22.0, PyTorch 2.9.1+cpu. Five workers used 779.75 combined worker-seconds for training after the shared warm-up. Wall time was 265.5 seconds including parity and validation, excluding post-hoc diagnostics and reporting. The 345-second per-seed guard matched Phase 6.

## Next step

Before training again, test whether the same policies change actions when opposing queues are swapped at a fixed age and phase. Compare against both minimum and maximum fixed cycles on new development traces. If the policies ignore traffic, test a single off-policy correction or a relative action-value formulation under a matched budget. Do not select a checkpoint on the final test set.
