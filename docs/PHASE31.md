# Phase 31 — Fresh comparison at similar intervention rates

**The traffic-based policy had the best observed clearance and time outstanding. This pilot does not establish a reliable advantage.** The extra conflict sensors did not demonstrate better gridlock prevention with this extension rule. Keep the traffic policy as a benchmark. Do not use the warning as a validated training target.

## Results across 60 new surge traces

| Controller | Extensions | J1 / J2 | Cleared | Unfinished vehicles | Mean time outstanding (s) | Mean delay on 57 common completions (s) |
|---|---:|---:|---:|---:|---:|---:|
| Original | 0 | 0 / 0 | 58 | 466 | 1218.92 | 1163.83 |
| Warning | 41 | 5 / 36 | 58 | 1188 | 1238.36 | 1155.43 |
| Traffic | 39 | 20 / 19 | 59 | 430 | 1204.36 | 1150.88 |

The 3.33 percentage point frequency gap met the fixed ten-point tolerance. Every extension added exactly 30 seconds to that green. Total direct extensions were 1230 and 1170 seconds. The median intervention was at 789 s for warning and 1185 s for traffic. Similar frequency did not imply similar location or timing. Both acted on 31 traces, with identical actions on nine. Neither acted on eleven. Identical interventions and no-action pairs reproduced the same signals, queues and trip records. All 180 simulations had zero teleports and collisions.

## What changed

- **1833** had 430 unfinished vehicles under every policy. Neither acted within the eligibility window. The J2 blockage onset was 2648 s. In a separate retrospective scan without the 2100 s limit, the original trajectory's first qualifying traffic and warning opportunities were at 2141 and 2637 s. Whether either would have helped is unknown.
- **1834** cleared under original and traffic. Warning extended J2 at 789 s and 758 vehicles remained unfinished, including 565 awaiting entry. Traffic extended J1 at 1737 s. This single trace contributed about 30 of the 34 seconds of mean warning minus traffic difference across all traces.
- **1840** had 36 unfinished under original. Both policies cleared it, extending J2 at 789 s for warning and 888 s for traffic. An identical warning time and light on 1834 and 1840 led to opposite clearance effects.

## Paired effects

| Contrast | All-trace time outstanding, s (95% interval) | Common completion delay, s (95% interval) |
|---|---:|---:|
| Warning minus original | +19.44 [−27.95, 92.57] | −8.40 [−30.54, 14.37] |
| Traffic minus original | −14.57 [−31.79, 1.41] | −12.95 [−30.34, 3.61] |
| Warning minus traffic | +34.00 [−8.65, 103.39] | +4.55 [−12.53, 21.62] |

On common completions, mean p95 trip delays were 2354.55, 2331.52 and 2329.06 s for original, warning and traffic. Mean worst-origin delays were 1670.49, 1670.94 and 1666.79 s. At 1500 s mean completion was 36.88%, 36.84% and 37.27% across all traces. See paired.csv for stopped time, queue tails, completion and subgroup results. The all_complete rows use the same 57 traces throughout. The all rows for trip delay use available pairs only.

## Prospective design

The earlier 60 Phase 28 surge traces (1700–1759) supplied calibration data only. At opportunities where the baseline switched at age 30 through second 2100, the warning qualified in 40 traces. We set the traffic threshold from each original trace's maximum pressure advantage to match this count. We used no trip outcomes for calibration. Both policies would have intervened on 40/60, with ties resolved in J1 then J2 order. The protocol fixed a maximum absolute frequency difference of ten percentage points on fresh data.

We then generated 60 new surge traces (1800–1859, SUMO seed trace + 10000) from the training split, once per trace. The three controllers saw identical routes, seeds, clock rules and settings. The original controller is the Phase 28 reference setup, with its scheduled J1 prelude, one common J1 HOLD at the selected anchor and frozen Phase 15 A seed 11, update 750. The validation mode flag disables learning. No validation or final demand was generated.

Each intervention policy can once per run replace a planned switch at age 30 with another 30 seconds of green, reaching the 60-second cap. Three seconds of yellow follow as usual. The original logic then continues with the observed state. A first qualifying switch must occur by 2100 seconds. This common window limits intervention late in the drain. The extension tests one response to an indicator. It cannot determine whether other actions would work better.

- Warning uses ten seconds without local exit and two vehicles on potentially conflicting internal movements, each on its current lane for at least ten seconds and one for at least thirty. Conflict masks describe potential interference. They do not prove physical obstruction.
- Traffic uses no internal conflict or exit history. It scores the green approaches against the opposing approaches. Each side scores three times its halted count minus the sum of downstream queues over possible turns. Extend when green minus opposing pressure is at least 34 in those scaled units. External departure lanes are treated as sinks.
- Both policies use current or past observations only. An offline reconstruction from original logs checks the first eligible action. The audit verifies pre-action signal and queue histories, actual extension lengths and frozen weights. Inactive branches must exactly reproduce original queues and trips. Identical triggers are cross-checked against one another.

## Evaluation

The independent sampling unit is the traffic trace. Primary comparisons include every trace. Time outstanding averages arrival minus scheduled departure per vehicle, using 6000 seconds as the endpoint for unfinished vehicles, including those still pending. This includes free travel and is a lower bound for unfinished trips. Trip delay is timeLoss plus departure delay on complete runs. The shared complete subset excludes any trace with a timeout under any controller. It can therefore hide severe failures.

Paired differences are first controller minus reference. Intervals use 10000 paired bootstrap resamples of traces. Failure-rate intervals use Wilson bounds. Few failures and one frozen seed limit inference. Subsets selected by realized action or completion are descriptive. No tuning followed the fresh comparison.

A local gridlock label requires unfinished demand, no network arrival or local exit in the final 300 seconds, and at least two persistent internal occupants at that junction. Retrospective onset marks continuous presence of the final persistent lane/vehicle set. A warning time and a gridlock onset need not coincide.

## Recommendation

Before training, investigate the common action cutoff on 1833 and the opposite outcomes on 1834 and 1840. Test whether site and timing explain the gap under matched legal interventions. Keep this panel for development after inspection. Use new training demand for independent confirmation. The interactive comparison.html file works offline.

## Reproduction

Base d157fb8, Python 3.12.16, CPU torch 2.9.1, SUMO 1.22.0. Collection including calibration and parity took 339 seconds with five workers. All 164 tests, simulator parity and 116 legacy hashes passed. No training or final demand access. Substitute newly printed directories on repeat.

    .\.venv\Scripts\python.exe -m research.phase31.calibrate
    .\.venv\Scripts\python.exe -m research.phase31.collect
    .\.venv\Scripts\python.exe -m research.phase31.audit runs/phase31-cgjepsnj
    .\.venv\Scripts\python.exe -m research.phase31.overlap runs/phase31-cgjepsnj runs/audit31-qlrvqit_
    .\.venv\Scripts\python.exe -m research.phase31.viewer runs/audit31-qlrvqit_
