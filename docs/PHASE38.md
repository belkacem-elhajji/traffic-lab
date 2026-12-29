# Phase 38 — Can J2 tell when to extend green?

**No reliable decision rule emerged.** Both focal cases cleared with 10 and 15 extra seconds. The reversal involved five seconds versus switching immediately. A visible conflict at J2 was transient in 1520, while the gridlock in 1524 formed at the other junction without an early conflict warning. Downstream queues were high in almost every surge.

## What was observable

All 30 J2 triggers were phase 2 at green age 30. The pressure advantage was at least 34. These two decisions were 198 seconds apart in their respective simulations.

| Pre-action observation | 1520 at 789 s | 1524 at 987 s |
|---|---:|---:|
| Pressure advantage | 43 | 51 |
| J2 → J1 connector vehicles / halted | 35 / 22 | 38 / 24 |
| Nearest vehicle front from connector entrance | 7.06 m | 1.78 m |
| Halted on reverse connector | 26 | 25 |
| J2 seconds since last exit | 33 | 3 |
| J2 longest conflicting overlap | 30 s | 0 s |
| J1 phase / age | 2 / 35 s | 0 / 17 s |
| J1 conflict overlap | 1 s | 0 s |

Front position is a snapshot proxy for how far the queue reaches back. It does not measure usable clearance or guaranteed storage. The snapshot contains positions beyond the agent's standard observation. The rule comparison below uses queue and monitoring history only.

## How the trajectories separated

**1520.** The two occupants at J2 (v506_0 and v553_4) were on conflicting paths. With either immediate switching or five extra seconds, J2 was empty 30 seconds later with six observed exits. At 60 seconds J2 had served 15, 12, 6 and 6 vehicles for 0, 5, 10 and 15 seconds. The slowest initial discharge still cleared. At 600 seconds the failing five-second branch had actually served more at J2 than immediate switching (139 versus 122).

The five-second branch later trapped a different group. At second 1624 v537_5 entered the straight movement toward J1. At 1636 v838_2 entered a conflicting left turn from the reverse connector. Neither left its internal lane before the cutoff. Three more vehicles joined by 1693. Four of the five were headed to the same connector. The last J2 exit was at 1635. With immediate switching, v838_2 had already arrived at its destination at 1587, before v537_5 reached that internal lane at 1889. All five arrived under every other duration. Only the five-second branch failed, leaving 875 unfinished.

**1524.** J2 had one internal occupant. The connector toward J1 was more crowded and J1 was serving another phase. In the next minute, J2 recorded 11 exits in every branch, but J1 recorded 12, 19, 21 and 22. Immediate switching left seven halted on the connector versus two for every extension. This early advantage did not persist uniformly. At 600 seconds J1 had served 161 with immediate switching versus 151 with five extra seconds.

With immediate switching, v585_3 entered a J1 left turn from the connector at 1667 and v1014_0 entered the conflicting through movement toward J2 at 1668. Five occupants were continuously trapped by 1733. The last J1 exit was at 1684. With five extra seconds v585_3 had finished its journey at 1497 before v1014_0 reached the movement at 1904. Every extension cleared all five vehicles. Immediate switching left 837 unfinished.

These matched simulations isolate the total effect of changing one extension. Later phase offsets and vehicle order changed with it. The records show how conflicting vehicles came to coincide hundreds of seconds later. They cannot identify a unique cause of the later blockage or prove that one particular vehicle blocked another. Geometric conflicts indicate possible interference.

## Offline decision check

At each J2 trigger choose 10 seconds when the rule fires, otherwise zero. Ten was the shorter duration that cleared every Phase 37 trace. This is retrospective selection. High downstream congestion means at least 18 halted on the J2 → J1 connector. Persistent conflict requires at least 10 seconds without an exit and two conflicting occupants present together for at least 10 seconds with one dwell of at least 30 seconds. Thresholds come from earlier diagnostics. Rules combine them without fitting new thresholds.

| Extend when | Extensions / 30 | Gridlocks | Change in outstanding time, all 30 | Change on 28 other cases [paired 95% interval] | Remaining wait change on 28 |
|---|---:|---:|---:|---:|---:|
| Never | 0 | 1 | 0 | 0 | 0 |
| Always | 30 | 0 | −63.0 | −0.5 [−21.1, 19.9] | +6.2 |
| High downstream | 21 | 0 | −63.8 | −1.3 [−20.6, 18.3] | +5.0 |
| Persistent conflict | 13 | 1 | −8.0 | −5.3 [−21.4, 9.0] | −1.1 |
| Both | 12 | 1 | −9.7 | −7.1 [−22.6, 6.7] | −2.8 |
| Either | 22 | 0 | −62.1 | +0.5 [−19.5, 20.3] | +6.7 |

Changes are seconds per vehicle relative to switching immediately, averaged equally across scenarios. Outstanding time includes all vehicles through arrival or second 6000. Remaining wait follows IDs already pending at the trigger. The 28 controls exclude both focal cases. They are a sensitivity check on the same panel. Paired percentile intervals use 10000 trace resamples. No multiple-comparison adjustment. One baseline failure dominates the apparent benefits. No rule demonstrated a reliable improvement.

High downstream congestion flagged 17 of 18 surges. The combined rule missed 1524 and increased outstanding time on 4 of its 11 other activations. On 1514 the same J1 phase and age as 1524, 38 downstream vehicles, three seconds since a J2 exit and zero overlap accompanied a **34.7-second penalty** for extending by ten. On 1524 the same choice saved 1785.8 censored seconds per vehicle. Even this close match does not specify a dependable action.

## Next experiment

Keep the controller unchanged. Examine continuous traces at both lights in the 30–120 seconds before persistent conflict forms. Compare with matched temporary conflicts that clear, using only observations available at each candidate decision. Measure lead time to a legal action, false alarms per simulated hour, and changes in discharge and connector clearance. Use independent development demand for any subsequent intervention test. Two failures cannot support training a reliable warning classifier.

## Reproduction and limits

Base 0a843f3. Python 3.12.16, archived SUMO 1.22.0 trajectories, frozen Phase 15 A seed 11. No new simulation or training. The analysis uses 18 surge and 12 directional J2 decisions with all four branches each. It excludes J1 triggers and non-triggers. It cannot evaluate repeated interventions. Phase 37 supplies the matched trajectory checks, original controller, signal constraints and pending cohorts. See results/phase38 for states, post-action windows, trapped IDs, rule comparisons and source hashes. The history file repeats final outcome columns for reference. Never use them for prediction. The states file includes outcome columns beginning with unfinished, outstanding and delta10, excluded from the rules.

    .\.venv\Scripts\python.exe -m research.phase38.diagnose
    .\.venv\Scripts\python.exe -m research.phase38.locks
    .\.venv\Scripts\python.exe -m unittest discover -s tests

Verified 120 branch evidence sets and pre-action snapshots, 116 legacy hashes and 181 tests. Source runs/phase37-qvkiju0i. Outputs runs/phase38-i1ndr1zh and runs/locks38-4jjf4t3d. No final test access.
