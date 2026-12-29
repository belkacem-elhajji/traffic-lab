# Phase 46 — What to do with a J1 extension

**Keep frozen B unchanged during active demand.** Neither moving vehicles nor recent requests identified a reliable opportunity to shorten or cancel an extension while protecting both secondary roads. No training, default change or final traffic access.

## Active demand

Paired changes from keeping B's extension, in seconds per scheduled vehicle. Each intervention occurs once. Lower is better. Means average sampled states equally. Road metrics group entire trips by entry origin. A positive value can include effects at either junction.

| Action at the sampled state | Network | E0 | −E2 | −E3 | −E2 p95 | −E3 p95 |
|---|---:|---:|---:|---:|---:|---:|
| Keep | 0 | 0 | 0 | 0 | 0 | 0 |
| Switch | −3.32 | +10.71 | +9.37 | +4.76 | +23.06 | +27.24 |
| Shorten by 5 s | −2.56 | +3.08 | +7.12 | +3.62 | +20.13 | +19.07 |
| Keep if moving, otherwise switch | −1.04 | +5.45 | +3.69 | +2.97 | +10.34 | +10.99 |
| Keep if recent, otherwise switch | −2.08 | +4.95 | +4.40 | +1.84 | +12.58 | +12.63 |
| Planned adaptive rule | −1.82 | +6.08 | +5.42 | +3.84 | +16.06 | +16.85 |

The planned rule keeps after any side request in [t−15,t), shortens by five seconds with moving traffic alone and switches if neither signal is present. It changed 47 of 82 active decisions. The two single-indicator rules are exploratory. The criterion required no failures or increases in either side mean or p95. All active alternatives failed.

For the planned rule, trace bootstrap 95% intervals were [−4.96, +0.61] network, [−5.33, +16.51] E0, [+3.17, +7.92] −E2 and [+2.20, +5.25] −E3. Network p95 changed −9.12 s, stopped time −1.25 s, p95 queue −0.29 vehicles and completion at 1,500 s −0.02 percentage points. Outstanding time over the next 120 s decreased by 64.84 vehicle-seconds [−82.05, −47.80]. This integrates scheduled but unfinished vehicles, including entry wait and travel, and cannot establish long-run fairness.

## When all three actions differ

Only 26 active states had a 10 or 15 s proposal. In 56 others, shortening and switching were identical. The longer decisions show why the distinction matters.

| Longer proposal | States | Action | Network | E0 | −E2 | −E3 |
|---|---:|---|---:|---:|---:|---:|
| Recent and moving | 11 | Shorten | +4.80 | +17.84 | +7.68 | +4.71 |
| Recent and moving | 11 | Switch | +2.13 | +58.02 | +18.41 | +17.64 |
| Moving alone | 8 | Shorten | −9.09 | −8.83 | +5.08 | +4.78 |
| Moving alone | 8 | Switch | −11.76 | −20.47 | −5.33 | −15.80 |
| Neither | 7 | Shorten | −6.94 | +15.34 | +5.59 | +4.13 |
| Neither | 7 | Switch | −8.65 | +54.90 | +26.94 | +20.74 |

Across the 26, shortening versus switching reduced E0 delay by 24.07 s but still cost 8.96 s relative to keeping. The favorable moving-only switch average is exploratory. Six of eight decisions came from seed 11, two from 37. E0 worsened in four and −E2 in five. Across all longer active decisions, seed 11 provided 21. Every recent active case also had moving traffic. These data cannot disentangle independent causes or support a general switching rule.

## Drain

At 40 separate states from 1,500 s onward, switching changed network delay by −1.00 s [−1.94, −0.10], E0 by −0.69 s and both secondary means by less than 0.02 s in magnitude. Network delay rose in 14 cases. Shortening changed network delay by −0.21 s [−1.03, +0.63]. The simulator stops new requests during drain. This special condition cannot justify switching during a gap in live demand.

## Reproduction and limits

From Phase 45 B decisions on eight directional validation traces 2901 through 2922 in steps of three and frozen Phase 41 episode 30 seeds 11, 23, 37, 53 and 71, 743 opportunities passed the combined gate. At J1 phase 0 age 30, B wanted more green, pressure favored switching, both side queues were clear with low recent means and no side entry backlog, and main demand or entry backlog qualified. Moving means lane count minus halted count on −E2 and −E3, already observable to B. It gives no distance or arrival time. Recent uses past scheduled requests, requiring upstream counts.

Random seed 4600 selected one state per occupied trace × checkpoint × traffic group × extension class (5 or longer). The 122 references reuse 34 trajectories. Each of 165 alternatives reran the same route, SUMO seed, settings and frozen weights from the beginning with matched signal and queue prefixes, observations and greedy predictions at the decision. Only the sampled action changed. B then controlled both signals greedily. All completed within the 6,000 s limit with zero collisions and teleports. Signal verification covered realized durations and clearance. SUMO parity passed. Pilot cost 187.2 s with five workers. The tests initially exposed unnecessary feature lookups in the report selector. After correction all 213 passed.

The comparison isolates one action under simulated continuation. It does not evaluate repeatedly applying a new policy. Phase 45 contains whole-run fixed, actuated and pressure references on the same traffic. These cannot serve as matched controls at a particular B state. Intervals use 5,000 paired whole-trace resamples conditional on the checkpoints. Seed ranges are in summary.csv. Eight traces, selected opportunities, repeated histories and multiple exploratory comparisons limit generalization. See paired.csv for state effects, outcomes.csv for levels and plan.json for the sample.

**Next experiment.** On fresh directional validation demand, compare matched branches using distance and speed to estimate which side vehicles can actually reach the stop line within the proposed extension. Balance longer proposals across checkpoints where possible. Measure service through the next two cycles and full-trip outcomes. Keep drain separate and retain the same fairness checks before any training.
