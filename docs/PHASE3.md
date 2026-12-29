# Phase 3 · Two-junction controller and paired pilot

**The original cutoff excluded every heavy-traffic comparison.** At 2,100 seconds only the four light traces finished for all three controllers. The other 24 runs still had vehicles outstanding. Scoring only the finished vehicles would hide their delay. We kept these failures and repeated the entire suite with a 6,000-second cap chosen after observing the failures. All 36 finished by second 4,059 with zero detected collisions or teleports. Signal and queue logs matched byte for byte through each original stopping point. This is exploratory evidence.

## What changed

Both lights decide from the same observation once a second. Each has an independent phase clock verified against SUMO after every step. A switch request before 30 seconds is ignored. Holding can extend the native 42-second green up to a 60-second maximum chosen for this pilot. Both three-second yellows are mandatory. The network has no all-red phase. We preserve its four states in order and reject unknown plans. This is simulation only.

Native fixed timing receives no commands. A separate scripted replay matched its 322 trips, all 3,198 signal observations and lane queues on the seed-42 fixture. That fixture has no weight in these results.

The actuated rule switches on a stopped red-side call when both green approaches are empty. It sees whole lanes, so a distant vehicle can keep green active. The max-pressure variant compares halted incoming vehicles minus the average downstream queue for each incoming lane. Ties hold. Equal turn weights approximate the network and do not capture its actual turning proportions. Neither baseline was tuned.

## Results with extended clearance time

Each row averages four independent demand traces equally. Delay is SUMO time loss plus departure delay per scheduled vehicle, in seconds. Δ is the within-trace difference from fixed, with sample standard deviation across four differences. Negative values favor the alternative. P95 and worst origin are averages of per-trace 95th percentiles and highest origin means. Stopped time excludes pre-insertion delay. Arrived is the fraction of scheduled vehicles home by second 1,500. Q95 counts halted vehicles across all eight approaches at the 95th percentile during demand.

| Demand | Policy | Delay | Δ ± SD | P95 | Worst origin | Stopped | Arrived | Q95 |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| Light | Fixed | 35.49 | — | 75.16 | 41.33 | 20.9 | 94.0% | 11.50 |
| Light | Actuated | 37.37 | +1.88 ± 2.36 | 95.49 | 49.45 | 23.4 | 94.4% | 13.00 |
| Light | Pressure | 32.61 | −2.87 ± 1.09 | 75.94 | 39.02 | 18.2 | 95.6% | 9.50 |
| Directional | Fixed | 731.98 | — | 1933.39 | 1491.58 | 202.3 | 52.6% | 110.75 |
| Directional | Actuated | 604.47 | −127.50 ± 31.35 | 1635.85 | 1333.60 | 195.9 | 54.6% | 120.75 |
| Directional | Pressure | 460.29 | −271.68 ± 36.24 | 1352.32 | 1074.18 | 162.0 | 61.4% | 112.25 |
| Surge | Fixed | 1021.87 | — | 2384.56 | 1744.17 | 217.2 | 40.2% | 161.50 |
| Surge | Actuated | 1055.17 | +33.30 ± 61.69 | 2250.92 | 1767.64 | 208.1 | 38.1% | 174.75 |
| Surge | Pressure | 1098.10 | +76.23 ± 154.54 | 2241.28 | 1577.99 | 207.9 | 38.4% | 146.75 |

Pressure reduced mean delay on all four light and all four directional traces. During surges it won only twice. Its lower worst-origin delay and lower P95 came with higher average delay. Keep both service and delay metrics when selecting a learned policy. Four traces per regime cannot establish a general winner.

## Protocol for the next comparison

- Freeze the 6,000-second cap for all policies before training. Start empty with zero warm-up, generate traffic for 1,500 seconds, continue control until everyone arrives or the cap is reached. Never drop failed cases. Report failures per policy and withhold a suite ranking on any incomplete block, mismatch, collision or teleport.
- Use the same XML, simulator version, seed, one-second step, starting phases and timing rules per trace. Disable teleport timeout. Log requested, legal and applied actions separately. No future traffic is visible to adaptive policies.
- Demand uses independent per-second draws at six origins and uniform choice among five destinations. Light probability is 0.04. Directional uses 0.34 at E0, 0.11 at −E6 and 0.045 elsewhere. Surge uses 0.26 during seconds 375–1124 and 0.06 otherwise. These synthetic extremes are uncalibrated.
- Pilot demand seeds are 100–103, 110–113 and 120–123 respectively. SUMO seed equals demand seed plus 10,000. Reserve 1000–1999 for training, 2000–2999 for validation and 3000–3999 for final testing. Only pilot demand was generated. Select models on validation and disable exploration for scoring.
- Windows, Python 3.12.16 and SUMO 1.22.0 with bundled TraCI. Four workers took 28.52 s for the original suite and 34.80 s for the extended suite including parity checks. This measures simulation cost only. No learning was run.
