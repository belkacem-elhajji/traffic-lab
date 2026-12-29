# Phase 29 — Can one legal timing change avert a timeout?

**Extension and coordination each cleared all three previous failures at the first warning. Every strategy increased delay on some recovered traces.** All 117 control interventions cleared. No strategy established harmlessness or a general benefit.

| First-warning intervention | Failures cleared | Controls with higher delay | Mean paired change in delay, s/vehicle (95% interval) | Worst origin mean change |
|---|---:|---:|---:|---:|
| Extend | 3/3 | 22/39 | +5.33 (−24.65 to +35.45) | +28.44 |
| Earliest legal switch | 2/3 | 7/39 | −13.69 (−40.19 to +15.57) | −6.32 |
| Coordinate | 3/3 | 23/39 | +14.70 (−19.61 to +48.48) | +52.40 |

Ten early-switch control runs exactly reproduced baseline timing and trips. All intervals for mean delay include zero. On 1724, the hardest control for every strategy, the increases were 312.21, 324.75 and 219.11 seconds per scheduled vehicle respectively. Avoid automatic intervention at every warning.

## Three failures

| Trace | First alert at J2 | Original unfinished | Extend end | Early end | Coordinated end |
|---|---:|---:|---:|---:|---:|
| 1709 | 1977 | 699 | 3642 | 6000 timeout | 3639 |
| 1739 | 426 | 1010 | 3569 | 3566 | 3677 |
| 1758 | 657 | 979 | 3938 | 3920 | 4052 |

All times are simulated seconds. J2 was already scheduled to switch at minimum green on every first alert in this table. The early strategy advanced the partner J1 by 25 seconds on 1739 and one second on 1758. On 1709 neither light could switch sooner and the original 699 unfinished remained. Coordination on 1709 delayed J2 by 29 seconds, just one second less than extension, with the original J1 timing. These comparisons cannot attribute the benefit uniquely to coordination.

Waiting until J2's later warning at 1086 on 1739 or 1350 on 1758 left 1010 and 979 vehicles unfinished respectively under every strategy. Both later warnings followed the final local discharge on the baseline. The first alerts on these two traces preceded formal blockage by 667 and 698 seconds. Small changes that far upstream can change many later decisions. Clearance here does not validate the warning as a specific predictor. A matched timing control independent of the warning would help distinguish prediction from general sensitivity.

## Study design

Phase 28 had 60 surge traces. We included all 42 with at least one legal persistent-conflict warning and changed the schedule once at the first such warning, breaking simultaneous ties by light ID. The other 18 would see no intervention. The primary panel consists of three previous timeouts and 39 congested recoveries with false alarms. The latter are the relevant controls for the risk of acting. These results are conditional on this selection.

- Extend the warning light's current green to age 60. Leave its partner under the original controller.
- Switch each light at its earliest legal time from the alert onward. If the original policy already switches at 30, there may be no change.
- Coordinate by ending both current greens simultaneously at the earliest common legal time. This can both extend one green and shorten the other. The lights may serve different directions. This tests one coordination rule.

All interventions retain 30–60 seconds of green and three seconds of yellow. Each light returns to its original decision logic after its scheduled change. That logic includes the Phase 28 prelude and J1 HOLD when still pending, then frozen Phase 15 A seed 11 at update 750. When an intervention coincides with a planned action, it takes precedence. Later choices can change in response to traffic. The same demand files, simulator seeds and configuration were reused for each branch. The audit checks pre-intervention signal and queue histories, actual switch times, unchanged weights, no exploration, safety, and exact queue and trip equality when signal timing stayed unchanged.

The secondary panel deliberately waits for the later warnings on 1739 and 1758 identified from the Phase 28 outcomes. These start from the original trajectory without the first intervention. For 1709 the near-event warning was already the first. Secondary results are retrospective timing diagnostics and do not enter primary counts.

## Reading the evidence

Each paired.csv row records baseline and intervention outcomes. Positive delay differences are worse. The primary mean delay is timeLoss plus departure delay per scheduled vehicle, only for complete pairs. Unfinished runs retain their failure status. Burden averages seconds outstanding since scheduled departure through arrival or the 6000-second cutoff, including pending demand. It is a censored measure of time in the system and includes free travel. Summary means and 95% percentile intervals use 10000 paired resamples of traces. Intervals for three failures are especially unstable. Comparisons are descriptive with no multiplicity adjustment. There is only one controller seed and these development traces were selected using earlier outcomes.

The files also contain p95 delay, stopped time, worst origin mean delay, queue tails, completion at 1500 seconds and final completion. Finishing by cutoff establishes clearance, not absence of temporary jams or a causal explanation for the original failure.

## Next experiment

Compare first-warning intervention against equally legal, phase- and demand-matched timing changes without a warning. Include recovered controls such as 1724, track worst-origin harm and leave independent traces for confirmation. No training yet.

## Reproduction

Base 832cad4, Python 3.12.16, CPU torch 2.9.1, SUMO 1.22.0. Five workers completed 132 simulations in 177.1 seconds including parity checks. All 154 tests and 116 legacy hash checks passed. No collisions or teleports. No model fitting or final traffic access. Substitute the newly printed output directory on repeat.

    .\.venv\Scripts\python.exe -m research.phase29.collect
    .\.venv\Scripts\python.exe -m research.phase29.audit runs/phase29-pa9ppu7_
