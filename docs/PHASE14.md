# Phase 14 · Does a minimum return duration prevent early holding?

**Protecting 120 seconds prevented the early shift to universal holding in this 150-update experiment.** It restored the same choices as the uncorrected agent on the fixed decision bank. Every junction network still made a constant choice on the broader validation sample at update 150. There is no evidence yet of adaptive control or a delay improvement.

## Intervention

We reused the saved unoptimized episode-15 checkpoints and episode-16 decision intervals for five seeds (11, 23, 37, 53, 71) and two independent junction networks per seed. The three variants began at the same weights, target weights, replay order and RNG state within each seed and junction. All used the same reward, elapsed-time discount of 0.995 per second, architecture, Adam learning rate 0.0003, smooth L1 loss, gradient clipping and batch size of 128. No new data entered replay. We checked every sampled index against the shared sequence during optimization. All 30 learners stopped at 150 updates. Neither the 250 nor the 1,000 target-copy schedule reaches its first copy in this block, so they share this run.

- **A, Phase 8:** keep all intervening actions through the first free decision at or beyond 120 seconds.
- **B, Phase 10:** stop before the first intermediate action disagreeing with the current greedy choice, with the same 120-second nominal endpoint.
- **C, protected:** ignore disagreements before 120 seconds and cut at the first disagreement thereafter. We chose the first free decision at or beyond 240 seconds as the outer endpoint so the correction could operate after the floor. A 120-second cap would make C identical to A by construction.

All arms retain the sampled first action. Forced signal intervals count in elapsed time. The bootstrap uses the target value at the online greedy action, discounted by actual elapsed seconds. True terminal states end a return immediately with no bootstrap. There were no incomplete training trajectories. The floor and longer cap are jointly changed in C. This tests that design as a unit and does not establish a unique minimum duration or separate the cap's effect from the floor.

## Primary results

The fixed bank contains the same 240 age-30 observations used in Phase 13. Each seed and junction sees the same 24 inputs in A, B and C, drawn from both Phase 12 policy families and both original target periods. The intervention is always at the first legal opportunity to switch. A negative mean gap, Q(switch) minus Q(hold), favors holding. Repeated observations and decisions on one network are correlated.

| Updates | A holds | B holds | C holds | A gap | B gap | C gap |
|---:|---:|---:|---:|---:|---:|---:|
| 0 | 143 | 143 | 143 | −0.0228 | −0.0228 | −0.0228 |
| 1 | 148 | 149 | 148 | −0.0234 | −0.0259 | −0.0234 |
| 10 | 147 | 179 | 147 | −0.0230 | −0.0481 | −0.0230 |
| 25 | 153 | 212 | 153 | −0.0260 | −0.0963 | −0.0260 |
| 50 | 149 | 215 | 149 | −0.0169 | −0.2120 | −0.0169 |
| 100 | 96 | 240 | 96 | +0.0162 | −1.0552 | +0.0168 |
| 150 | 96 | 240 | 96 | +0.0324 | −5.8829 | +0.0334 |

The first sampled milestone with universal B holding was update 100. At 150, C reduced hold frequency versus B by 60 percentage points (exploratory 95% interval 26.7 to 91.7 points lower). Its mean action gap increased by 5.916 [5.211, 6.697]. C and A agreed on all 240 inputs with a gap difference of +0.0011 [−0.0026, +0.0055]. All ten A/C online weight hashes matched at update 25, eight at 50 and none at 100 or 150. The late action agreement does not imply identical weights. Intervals use 5,000 crossed bootstrap samples of five seeds and twelve traces, stratified by regime. With five seeds and many repeated inputs, these are descriptive. No observed disagreements cannot establish equivalence elsewhere.

### The aggregate hides constant decisions

| Seed | A holds / 48 | B holds / 48 | C holds / 48 | C choices for J1 / J2 |
|---:|---:|---:|---:|---|
| 11 | 0 | 48 | 0 | Switch / switch |
| 23 | 24 | 48 | 24 | Hold / switch |
| 37 | 48 | 48 | 48 | Hold / hold |
| 53 | 0 | 48 | 0 | Switch / switch |
| 71 | 24 | 48 | 24 | Switch / hold |

As a secondary check, we evaluated the 4,418 original Phase 9 validation states for each seed, using only the actual observations at each junction. The same constant choices persisted across all 22,090 evaluations per arm, spanning green ages 30–59. A and C each had four always-hold and six always-switch networks. B had ten always-hold networks. These statements describe the sampled legal decisions only. Neither arm was scored in new traffic simulations.

## Did the duration protection work?

Each arm drew 192,000 entries including repetitions. The draw order contained 94,431 holds and 97,569 switches. Values below include early terminal returns.

| Arm | Mean hold return, s | Mean switch return, s | Overall mean, s | Median, s | p95, s | Cut before nominal end |
|---|---:|---:|---:|---:|---:|---:|
| A | 133.13 | 131.63 | 132.37 | 135 | 141 | 0% |
| B | 4.45 | 35.82 | 20.39 | 33 | 37 | 98.67% |
| C | 147.71 | 146.07 | 146.88 | 137 | 232 | 91.42% |

C had zero nonterminal returns under 120 seconds. True completion shortened 4.475% of C returns. In 46.90% of draws C continued beyond the first eligible endpoint. A greedy mismatch still caused a cut on most C draws. This cut rate is measured relative to C's longer cap. The intervention removed the substantial duration imbalance between holding and switching. Because replay never changed, feedback from collecting extra hold decisions was unnecessary for B's early behavior.

## Decision and next experiment

Keep A as the reference. C is a candidate for a longer controlled comparison. The next useful checkpoint is 750 updates, when Phase 13 first had stored weights showing strong preference. A future study should compare A and C on matched data, include an uncorrected longer-cap control to isolate the cap, and assess within-network traffic sensitivity before judging performance by delay, clearance, service fairness and safety in simulation. No further updates were run.

## Verification and reproduction

The two historical arms reproduced all 20 expected online weight hashes at update 150. The audit loaded and verified all 210 snapshots. The 83-test suite includes exact-floor cuts, a late disagreement at second 239, compulsory intervals, early completion, nominal cap and draw ordering. Python 3.12.16 and PyTorch 2.9.1+cpu. The pilot ran for 30.91 seconds on one PyTorch thread. Archived projects, prior runs and final test traffic were untouched.

Commands are in README.md. Raw evidence in runs/phase14-n0ywfxfo includes the 210 snapshots, sampled indices, update losses and horizon histograms. Derived results are in runs/analysis14-8f8gz_ky and results/phase14. The portable archives separate analysis data from local PyTorch checkpoints.
