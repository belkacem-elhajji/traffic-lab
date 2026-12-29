# Phase 28 — Can continuous monitoring predict gridlock?

**The primary warning produced too many false alarms.** It flagged 53 of 57 fresh recoveries continuously and 39 of 57 when restricted to legal decisions. Requiring a conflicting pair gave the same run-level counts as monitoring long stays alone. A stricter rule caught established stalls with few actionable false alarms but offered little evidence of advance prediction.

## Independent confirmation

We froze the rules before generating 60 training surge traces 1700–1759. SUMO seed was trace + 10000. Phase 27's setup used a scheduled J1 prelude, one HOLD and frozen Phase 15 A seed 11 at update 750. Both junctions were sampled every second. The rules were evaluated passively from time-aligned logs. They did not control the signals. All 60 outcomes are included, with no teleports or collisions. Collection took 130.5 s with five CPU workers.

Three runs timed out at 6000 seconds, with four affected junctions. The two events on 1758 share traffic. Counts below describe the sample, with too few independent failures to estimate sensitivity reliably.

| Rule | False runs, continuous | False runs, legal | Timely events, continuous | Timely events, legal |
|---|---:|---:|---:|---:|
| Long stays and exit gap | 53/57 | 39/57 | 3/4 | 3/4 |
| Conflict overlap alone | 57/57 | 48/57 | 3/4 | 3/4 |
| Primary persistent conflict | 53/57 | 39/57 | 3/4 | 3/4 |
| Stricter 20-second persistence | 47/57 | 31/57 | 3/4 | 3/4 |
| Persistence through green transition | 32/57 | 0/57 | 3/4 | 2/4 |
| Phase 27 thresholds at both lights | 16/57 | 16/57 | 0/4 | 0/4 |

A false run means at least one alert at either light during a completed simulation. Each trace counts once. Primary false rates were 93.0% (95% Wilson interval 83.3–97.2%) and 68.4% (55.5–79.0%) respectively. Even zero of 57 has an upper bound of 6.3%, above the provisional 5% benchmark. The green-transition rule is a secondary comparison. Its two apparently timely legal alerts occurred 52 seconds after the last local exit in each case.

## Did the primary warning arrive in time?

| Trace | Unfinished across network | Light | Onset (s) | Last local exit (s) | First legal alert in preceding minute (s) | Lead to onset (s) |
|---|---:|---|---:|---:|---:|---:|
| 1709 | 699 | J2 | 2014 | 1984 | 1977 | 37 |
| 1739 | 1010 | J2 | 1093 | 1034 | 1086 | 7 |
| 1758 | 979 | J2 | 1355 | 1298 | 1350 | 5 |
| 1758 | same run | J1 | 1371 | 1373 | none | missed |

Only 1709 had a timely legal alert before the last local exit, by seven seconds. On 1739 and 1758 the primary J2 rule had already fired much earlier outside the scoring window. No intervention was attempted. Last exit is a secondary timing check, not a proven point of irreversibility.

## Definitions and checks

We mapped internal lanes and turn continuations to SUMO movement indices and decoded the network's conflict masks. Two vehicles on the same path do not constitute a conflicting pair. The masks indicate potential conflicts and cannot establish that the vehicles physically blocked one another. We tracked vehicle identity on each internal lane and measured exits as new IDs on outgoing lanes. Changing lanes resets the stay clock.

The primary rule requires at least ten consecutive seconds without local exit, the same conflicting pair present for ten seconds and at least one member present for thirty. The stricter rule raises the gap and overlap to twenty. The green-transition rule also requires the gap and overlap to span the current green age plus four seconds, covering yellow and the preceding green. Legal scoring requires a live alert when both HOLD and SWITCH are allowed. Earlier alerts are not carried forward.

Event labels require an unfinished run, no network arrival or local exit during the final 300 seconds and two or more persistent internal occupants at that light. Onset is the start of continuous presence of the final persistent lane/vehicle set. Timely means any alert in the preceding 60 seconds at the affected light. The label uses hindsight and can lag loss of flow. Only past and current observations feed the warnings.

The separate development replay matched original signals, queues and trip records on 1408, 1621, 1626, 1647 and 1600–1607. The primary warning led known events by 5 and 39 seconds at legal decisions but flagged seven of ten recoveries. These traces are excluded from confirmation. See each panel's service.csv for completion, delay, queue tails and fairness. Incomplete delays remain blank.

## Next experiment

Use matched simulations to test whether a legal timing change actually improves clearance on 1709, 1739 and 1758. Include recovered controls with false alerts to measure harm. Keep phase limits and yellow intact. Treat these traces as development data going forward. Do not feed this warning into training as a validated target.

## Reproduction

Base ee436e7, Python 3.12.16, CPU torch 2.9.1, SUMO 1.22.0. All 149 tests, parity and 116 legacy hashes passed. No training or final demand access. Substitute newly printed directories on repeat.

    .\.venv\Scripts\python.exe -m research.phase28.dev
    .\.venv\Scripts\python.exe -m research.phase28.collect
    .\.venv\Scripts\python.exe -m research.phase28.audit runs/dev28-223vk9as
    .\.venv\Scripts\python.exe -m research.phase28.audit runs/phase28-wfmdief6
    .\.venv\Scripts\python.exe -m research.phase28.timing runs/dev28-223vk9as runs/audit28-8t31ib4o
    .\.venv\Scripts\python.exe -m research.phase28.timing runs/phase28-wfmdief6 runs/audit28-p3noduv1
