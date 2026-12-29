# Phase 25 — Why 868 vehicles never finished

**Trace 1408 developed gridlock inside J1 during the surge recovery.** Both signals continued granting green. Three vehicles occupied conflicting paths inside the intersection and the queue backed up into J2. The evidence rules out a missing green as the cause. Actual service stopped despite repeated green indications.

## Reconstructing the failure

Phase 24 used the same 1432 scheduled vehicles and seed 11408 for all four branches. At second 1016 J1 could legally hold or switch. Replaying the failed branch's recorded requests in SUMO reproduced the full signal and queue CSVs byte for byte and all trip records field for field. The replay added internal snapshots. No new model evaluations or training were needed.

| J1 first action and continuation | Arrived | End (s) | Mean delay per scheduled vehicle (s) |
|---|---:|---:|---:|
| HOLD, reference | 564 | 6000 limit | incomplete |
| SWITCH, reference | 1432 | 3982 | 1212.34 |
| HOLD, alternative | 1432 | 3787 | 1106.23 |
| SWITCH, alternative | 1432 | 3863 | 1133.74 |

The reference is Phase 15 A seed 11 and the alternative is Phase 17 balanced seed 37. The same demand cleared in three branches. HOLD alone was insufficient to explain the failure. No collisions or teleports occurred. The unfinished branch has no valid full-demand mean delay.

## Where the traffic stopped

- At 1600 s, 34 vehicles occupied E1 toward J2. A straight-moving vehicle (v1002_0) was already inside J1.
- By 1650 s two left-turning vehicles (v466_1 and v457_4) were each 0.10 m from the end of their first internal lane segment. The network lists each other's occupied lane and the straight vehicle's lane as conflicts for their next internal segments. The same three IDs, positions and zero speeds recur at every saved snapshot from 1650 through 6000.
- By 1700 s the reverse connector (-E1 toward J1) held 37 vehicles. The last insertion was at 1712. The eight approach queue counts remained unchanged from 1818. The last trip arrived at 1837. At 1838 the outbound E1 was empty while the internal blockage remained. The lead vehicles on all three external J2 approaches at cutoff were routed toward -E1.
- At cutoff 190 vehicles were halted on approaches and three inside J1. Together these account for all 193 vehicles still on the road. Another 675 were waiting to enter. The 564 arrivals, 193 active and 675 pending reconcile to 1432.

From 1838 through 5999, each of 24 controlled movements received 63 new green indications and 1890–1894 green seconds. The longest gap without green was 36 seconds. This includes permissive green, which still requires yielding. Physical conflicts can prevent service indefinitely even when the signal schedule is fair. Conflict geometry and sampled positions support internal deadlock. They cannot establish the exact first vehicle-level yielding decision or prove a simulator defect.

## Controlled timing checks

Each probe changed one J1 phase-0 green from its usual 30 seconds, then shifted the remaining recorded J1 schedule by the extension. J2 retained its original timing. The audit verified identical signal and queue histories before each change and actual phase states afterward. Yellow remained three seconds. These are open-loop timing interventions, so the change also affects subsequent coordination.

| Scheduled switch (s) | Extra green (s) | Result |
|---:|---:|---|
| 1578 | 1 | 868 unfinished at 6000 |
| 1578 | 30 | All cleared by 3958, mean delay 1222.53 s |
| 2040 | 30 | 868 unfinished at 6000 |

One early timing change prevented the failure. The later change failed to restore movement. This single selected trace cannot establish a general green duration, a rate of gridlock or superiority of either policy. All seven cases are reported in cases.csv including service, queue and fairness metrics. Other tables record the failed branch's movement service, conflict geometry and timeline.

## Before training

Keep the failed pair excluded from complete-return replay and visible in failure metrics. Next, test a warning based on occupied internal lanes, downstream storage and lost discharge during green across matched surge traces, including runs that recover normally. Measure false alarms and warning lead time before considering a preventive controller. Do not remove stalled vehicles or mask failures by changing teleport rules.

## Reproduction

Base 2502cd9, Python 3.12.16, SUMO 1.22.0, CPU. 116 legacy hashes and 134 tests passed. No final traffic accessed. Use newly printed directories on repeats.

    .\.venv\Scripts\python.exe -m research.phase25.replay
    .\.venv\Scripts\python.exe -m research.phase25.probe
    .\.venv\Scripts\python.exe -m research.phase25.audit runs/phase25-1gt2yilf runs/timing25-2zxaf5mz

The first probe attempt in runs/timing25-omql4nmu stopped before simulation due to an adapter name mismatch. The corrected probe run used a fresh folder. See runs/audit25-_2plp5v8 and results/phase25. The replay's failed service status is the expected reproduction.
