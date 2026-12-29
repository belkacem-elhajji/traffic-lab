# Phase 21 — Reward and return-window selection

**The lowest observed excess delay among finite windows came from counting all due, unfinished vehicles, with no discount and an exact 1,800-second window.** It favored the lower-delay branch in 92.27% of 1,552 completed comparisons. It uses 30 minutes of outcomes from both futures. This measures reward alignment on saved simulations, not the success rate of a live controller. We did not fit a model or change the training configuration.

## Decision for the next experiment

Use the fixed 1,800 s undiscounted outstanding count as an offline reference. For a future pilot with the existing legal-decision replay, prioritize outstanding vehicles at the first free decision at or after 1,800 s with gamma 0.9995, alongside the undiscounted legal winner. Keep a matched original control. Verify coverage, scaling, terminal handling and the weight carried by off-policy intermediate actions before training.

The legal undiscounted winner scored 89.76% and 1.01 s excess delay. The discounted candidate scored 88.79% and 1.03 s. Their small difference is insufficient to establish superiority. With 0.9995 the mean weight on the future estimate was 0.403 instead of 1, and the mean absolute omitted action difference was 60.74 instead of 196.29 reward units. This is a reason to test it, not evidence that optimization will be stable. Its mean absolute prefix was 5,744 units versus 221 for the original, so direct reuse of the old value estimates would be inappropriate. Exact cutoffs can fall inside compulsory phases. The existing network requires a legal two-action state to bootstrap.

## Results

Agreement measures how often the larger cumulative reward favored the branch with lower mean SUMO timeLoss plus departDelay through clearance per scheduled vehicle. Tied reward preferences split credit. Excess delay averages the cost of choosing the wrong branch, including zeros for correct choices. Lower is better. The primary ranking minimizes excess delay separately for fixed and legal windows. No learned bootstrap is included.

| Cost | Gamma per second | Window | Agreement | Excess delay, s |
|---|---:|---|---:|---:|
| Stopped + pending, original | .995 | Legal 120 | 48.32% | 12.76 |
| Stopped + pending | .995 | Fixed 120 | 55.48% | 11.71 |
| Stopped + pending | .995 | Legal 900 | 64.18% | 6.87 |
| Stopped + pending | .9995 | Legal 900 | 70.30% | 4.53 |
| Outstanding | 1 | Fixed 900 | 72.55% | 3.62 |
| Outstanding | 1 | Fixed 1,200 | 76.74% | 2.65 |
| Stopped only | 1 | Fixed 1,800 | 70.23% | 3.89 |
| Stopped + pending | 1 | Fixed 1,800 | 90.27% | 0.70 |
| Outstanding | .995 | Fixed 1,800 | 67.01% | 5.80 |
| Outstanding | .999 | Fixed 1,800 | 87.76% | 0.89 |
| Outstanding | .9995 | Fixed 1,800 | 90.72% | 0.63 |
| Outstanding | 1 | Fixed 1,800 | 92.27% | 0.56 |
| Outstanding | 1 | Legal 1,800 | 89.76% | 1.01 |
| Outstanding | .9995 | Legal 1,800 | 88.79% | 1.03 |

The fixed winner scored 91.29% on directional traffic and 93.29% on surge. Agreement ranged from 90.98% to 93.81% across model families. The 95% resampling interval for the pooled agreement was 88.43–96.07%, with excess delay 0.20–1.01 s. Its preferred action was SWITCH 47.62% of the time. The lower-delay action was SWITCH 45.68% of the time.

### What changes when the clock is allowed to run longer?

A legal window ends at the next free choice at or after the stated minimum. It may add up to 32 seconds independently on each branch. At 120 s, the original legal prefix preferred the shorter branch in 93.49% of unequal pairs. It changed the fixed-window choice in 37.69% of comparisons. At 1,800 s with undiscounted outstanding cost, legal windows averaged 1,814.88 s. They preferred the shorter branch 53.29% of the time when unequal and changed 5.48% of fixed-window preferences. Their extra delay versus exact timing averaged 0.45 s (exploratory 95% interval 0.003–1.16). Variable durations also change the observations included. This comparison alone cannot isolate a causal timing bias in a bootstrapped target.

The original discount effectively saturates early. Stopped plus pending at legal 900 s scored 64.18%, versus 64.43% at legal 1,800 s. Extending duration without changing the discount captures little more. With outstanding cost, gamma 1 through clearance agreed on every completed pair. That total closely mirrors scheduled-to-arrival time and therefore overlaps the delay outcome. It is an accounting check. None of the complete scored branches terminated before 1,800 seconds, and all finite-window results still omit later costs.

### Selection and robustness

The initial grid comprised 3 costs × 4 discounts × (4 fixed + 4 legal + clearance) = 108 combinations. The planned horizons were 120, 240, 480 and 900 s. Both winners reached the upper boundary, so an exploratory extension added 1,200 and 1,800 s, for 156 total configurations. The initial winners were fixed outstanding gamma 1 and legal stopped plus pending gamma 0.9995, both at 900 seconds. Each won nine of ten original selection folds. The expanded winners also reached the upper boundary, so a global optimum has not been established. Increasing the horizon further would approach the hindsight objective and depend on longer stretches of behavior-policy actions.

Each fold held out an entire directional trace and surge trace from the same replicate, across all seeds and models. We selected on the other 18 traces and pooled held-out decisions. All ten expanded folds chose 1,800 s in both window families. Fixed outstanding gamma 1 won nine folds. Legal outstanding gamma 1 won seven and gamma 0.9995 won two. The remaining fold in each family used undiscounted stopped plus pending. The pooled selection procedure achieved 92.07% with 0.71 s excess for fixed windows and 88.02% with 1.27 s for legal windows. Original-grid held-out results were 72.49% and 3.66 s fixed, 69.97% and 4.94 s legal.

The expanded search was informed by the first grid. The folds check consistency on previously observed training traffic. They are not independent validation. We resampled whole traces within regime and crossed them with five resampled model seeds 5,000 times. All arm and decision rows for a sampled seed/trace stay together. Intervals describe paired variation conditional on the candidate grid and decisions, without refitting the selection in each bootstrap or correcting for multiple comparisons. The 1,552 observations share traces, starting states and trajectories.

### Evidence and failures

We reconstructed the Phase 20 negative per-second costs from queue counts, route departures, insertion times and arrivals. Stopped counts monitored incoming halted vehicles. Queue adds due vehicles waiting to enter. Outstanding counts everyone due but unfinished at the end of each second, including moving and pending vehicles. All costs use the same divisor of 100. Legal endpoints came from the intervened junction's recorded free-decision intervals. The clock starts at intervention. The original discount reproduced 5,600 archived prefix records and every available completed total and exact 120-second return within 0.000001. The longer check independently reproduced the initial results on all 662 trajectories contributing to complete pairs.

Phase 20 recorded 685 histories, 663 cleared, 22 reached their time limit and none had recorded collisions or teleports. The scored panel uses A, C, D and balanced, five seeds and 80 states. Uniform duplicates A exactly and is excluded. We retained all 48 incomplete model-by-state pairs separately. At 40 both branches failed on the two late trace 1023 states. In eight cases on trace 1013 only SWITCH cleared. The original prefix and both expanded winners favored clearance in all eight. These are repeated outcomes from one state. No delay was invented for unfinished trips.

The Phase 20 recorded initial Q choice scored 51.55% on this panel. Initial fixed 30, fixed 42, actuated and Max Pressure choices scored 45.68%, 54.32%, 55.99% and 55.61% respectively. Only the initial decision differs before each frozen continuation. The rescored prefixes have access to observed futures that these live rules do not. No alternative reward was paired with a forecast trained under another discount.

### Files and reproduction

RESEARCH_LOG.md Phase 21 gives commands. The expanded ranking, strata, clearance, folds, decision comparisons and references are in results/phase21. The original ranking and folds are retained separately. The sensitivity table reports observed prefix magnitudes, remaining discount weights, mean absolute omitted differences and reversals versus full returns. Raw branch scores and configuration metadata are in the run folders. Use the same Phase 20 service records for queue tails, p95 delay, stopped time, worst approach and completion, since no new controller trajectories were generated.

Python 3.12.16, CPU PyTorch 2.9.1 environment, archived SUMO 1.22.0 outputs. All 116 tests passed and 116 legacy hashes matched. No new training, simulation, publication or final traffic access.
