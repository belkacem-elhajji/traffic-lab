# Final data guide

The independent sampling units are traffic traces and trained seeds. Rows for vehicles, seconds and decisions are correlated within a run. Repeated deterministic baselines count as one observation per trace.

| File | Contents |
|---|---|
| plan.json | 24 demand hashes, 20 controller assignments per trace, model fingerprints and locked protocol hash |
| gate.json, complete.json, audit.json | SUMO parity, run integrity, elapsed time and failure checks |
| runs.csv | One row per simulation, including censored cases |
| origins.csv | Six external origins per run, including incomplete service |
| summary.csv | Equal-weight controller and traffic-regime means |
| paired.csv | Agent B minus each comparator on shared completions for delay, tail and stopped time. All runs for other metrics |
| matched.csv | Same delay contrasts on each pair's own shared completions |
| seeds.csv | Per-seed estimates on the main comparison panel |
| replay.json | Recorded signal plans verified with the SUMO engine |
| report.json | Analysis code and input digests |

Delay is mean trip timeLoss plus departDelay. Tail is the nearest-rank 95th percentile of this sum. Stopped is mean SUMO waiting time. These fields are missing when a run or origin is unfinished. Queue is the 95th percentile network halted count over the demand period. Completion is the percentage arrived at 1,500 s. Burden is mean time from scheduled departure to arrival or censoring at 6,000 s. Entry is mean time from scheduled departure to insertion or that cap. Pending counts vehicles that never entered. Unfinished includes pending. Failed is an indicator per run or origin. Missing in summary.csv totals unfinished vehicles. Seconds is simulator wall time. Time measures are in seconds.

Seed zero marks deterministic rule baselines. B is the duration-normalized agent, new is Phase 48, hybrid is Phase 49, scripted is fixed 42 and graded is matched pressure. E0 and -E6 enter the corridor from its ends. -E2 and -E3 enter J1 from the sides, -E4 and -E5 enter J2. Origin metrics include all subsequent travel.

Intervals are paired 2.5th and 97.5th percentiles over 5,000 crossed seed and trace resamples. Lower delay is better. A positive diff means B had the higher value. See the locked protocol and final report for interpretation.
