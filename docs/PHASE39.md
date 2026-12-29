# Phase 39 — Could either intersection warn in time?

**The tested signals did not reliably separate impending gridlock from temporary congestion 30–120 seconds ahead.** Each of the six affected junctions offered three legal choices in that window. A local persistent conflict warned at none. A high downstream queue warned at all six, but also at 59 of 60 matched temporary conflicts and in every recovered surge. This is a retrospective warning study. It does not show whether an intervention would have worked.

## When the two Phase 37 failures became visible

| Scenario | First permanently trapped vehicle | First permanently conflicting pair | Last local exit | All final occupants stuck | Legal choices at affected light in the window |
|---|---:|---:|---:|---:|---|
| 1520, J2, +5 s | 1624 | 1636 | 1635 | 1693 | 1520, 1553, 1586 |
| 1524, J1, +0 s | 1667 | 1668 | 1684 | 1733 | 1564, 1597, 1630 |

**1520.** At 90 seconds to onset J2 had gone 25 seconds without an exit. Only two vehicles had exited in the preceding 30 seconds versus 3–12 among ten matched temporary conflicts. Yet discharge recovered to eight and then ten exits at 60 and 30 seconds to onset. The heavy queue plus slowing discharge warning coincided with a legal switch 83 seconds before onset. Neither light gave a persistent conflict warning in the window. A brief slowdown could easily be mistaken for a lasting blockage.

**1524.** J1 still recorded 12 exits in the 30 seconds ending 30 seconds before onset. J2 first met the persistent rule at second 1636, 32 seconds before J1's pair became trapped. J1 had switched six seconds earlier. J2 next had a choice at 1647, by which time its conflict had cleared. J1 next had a choice at 1663. Remembering the warning would leave five seconds before the pair formed, only two after a three-second yellow if switching. Whether holding then helps remains unknown.

## Which warnings separated the cases?

A hit requires a warning while both hold and switch were legal at the affected light, 30–120 seconds before the first permanently conflicting pair. The continuous column ignores legality. Temporary matches use the same legal test. False episodes count separate stretches of legal warnings at each light per simulated network hour across 115 recovered surge runs (122.17 hours). No artificial cooldown was imposed.

| Indicator | Continuous hits / 6 | Legal hits / 6 | Matched temporary hits / 60 | Recovered surges flagged / 115 | False episodes/h |
|---|---:|---:|---:|---:|---:|
| Downstream queue ≥18 | 6 | 6 | 59 | 115 | 68.57 |
| Queue ≥18 and discharge falling | 6 | 3 | 37 | 115 | 32.15 |
| Local conflicting pair ≥10 s | 0 | 0 | 3 | 101 | 2.64 |
| Local persistent conflict | 0 | 0 | 1 | 78 | 1.33 |
| Persistent conflict and queue ≥18 | 0 | 0 | 1 | 42 | 0.43 |
| Both exit gaps ≥10 s and both queues ≥18 | 0 | 0 | 0 | 35 | 0.42 |
| Persistence across green transition | 0 | 0 | 0 | 1 | 0.02 |
| Neighbor persistent conflict | 3 | 1 | 0 | 57 | 0.58 |
| Remember neighbor warning for 30 s | 3 | 2 | 4 | 106 | 3.73 |

The neighbor rule illustrates why a short matched window and full-episode false alarms matter together. It flagged no matched temporary windows at legal times, yet it would have prompted action in 57 recovered surges elsewhere in the runs. In Phase 37 alone it gave zero timely legal hits and flagged 29/58 recovered surges. The 30-second memory check was exploratory. It added a legal opportunity 81 seconds ahead in 1739. The other hit was J1 in 1758, 37 seconds ahead locally but **36 seconds after J2 was already locked**. Neither variant provided 30 seconds of usable warning in 1520 or 1524.

## Timing and interpretation

| Historical check | First stuck | Pair onset | Last local exit | Final group formed |
|---|---:|---:|---:|---:|
| 1709 J2 | 1948 | 1958 | 1984 | 2014 |
| 1739 J2 | 1025 | 1035 | 1034 | 1093 |
| 1758 J2 | 1289 | 1298 | 1298 | 1355 |
| 1758 J1 | 1347 | 1371 | 1373 | 1371 |

If the clock ends when the entire final group is trapped, the local ten-second conflict rule appears timely at five of six legal windows. Against the first lasting pair, first trapped vehicle or last local exit it scores zero. Using the full group can credit detection of a blockage that has already started. Waiting for an internal conflict is especially risky here.

## Design and limits

- Used one archived trajectory per scenario. Phase 37 uses zero extension except 1520 at five seconds to include both known failures. Phase 28 contributes all 60 older surge runs. This deliberately enriched panel has 140 trajectories, 135 completed and five failed. The 12 directional and eight light completions are included in the all-exposure CSV rows. No prevalence estimate or independent validation is intended.
- Outcome labels use the earlier terminal gridlock test, then trace the final occupants backward. Pair onset is the earliest second two geometrically conflicting occupants remained on their internal lanes through second 6000. This retrospective marker does not establish physical irreversibility. The stage before it may already be compromised. One event pair shares traffic. Six events from five traces give highly uncertain sensitivity.
- For each event, matched ten other completed surge traces from the same panel and junction with the same preceding phase, within 300 seconds of the event time. Prefer closest phase age, then time, with one control per trace per event. Ages differ by at most five seconds. Temporary episodes reached ten seconds of conflicting overlap, then had a local exit with no conflict overlap within 120 seconds of overlap onset. Sixty matches use 46 unique controls. The matched sets are descriptive and correlated. The controls file contains all candidates.
- Monitors and queues through second t are aligned with the signal decision at t. Future information is used only for labels, matching and scoring. Persistent means at least ten seconds without local exits, at least ten seconds of simultaneous conflicting occupancy and one dwell of at least 30 seconds. Across-green also requires both gap and qualifying overlap to span the green age plus four seconds. Slowing compares the latest 30 seconds of exits with the preceding 30. The pressure field here counts halted vehicles on the outgoing connector. The remembered rule retains the last active neighbor warning for up to 30 additional seconds. These are passive checks without any changes to signals.
- Timing CSV uses pair, first, exit and full anchors. The near column covers the final 1–29 seconds separately. A legal hit measures opportunity only. The logged policy may already switch. The three-second clearance and downstream response reduce usable time. No rescue probability was estimated.

## Recommended next experiment

Before training, use matched counterfactual simulations at the three recorded legal choices per focal failure. Compare the original switch with a single five- or ten-second hold followed by switching. Include matched recovering controls, verify identical histories, and measure clearance, time outstanding, pending wait and worst-origin service. Establish whether there is a useful time to intervene before trying to predict it. Keep this experiment separate from any later independent demand check.

## Reproduction

Base 6331f1d, Python 3.12.16, recorded SUMO 1.22.0, frozen Phase 15 A seed 11. All 186 tests and 116 legacy checks passed. Verified archived logs, inputs and simulator safety counts. No simulation, weight change or final test access. Use the printed analysis directory on repeat.

    .\.venv\Scripts\python.exe -m research.phase39.diagnose
    .\.venv\Scripts\python.exe -m research.phase39.match runs/phase39-a94_pjkw
    .\.venv\Scripts\python.exe -m unittest discover -s tests

Source archives are runs/phase37-qvkiju0i and runs/phase28-wfmdief6. Final outputs are runs/phase39-a94_pjkw and runs/match39-h0uqqn81. Earlier exploratory passes are preserved separately. See results/phase39 for the two-junction timeline, onset and warning tables, control matches, summaries and provenance.
