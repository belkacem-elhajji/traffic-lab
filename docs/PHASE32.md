# Phase 32 — Why three surge traces diverged

**The cutoff excluded both late opportunities on 1833. The warning on 1834 and 1840 identified a temporary blockage in both cases.** The same legal extension changed the subsequent traffic trajectory, but the available measurements do not identify a reliable way to predict the sign of that change.

## 1833 — A late opportunity

At 91 eligible baseline switches through second 2100, maximum pressure advantage was 25 versus the required 34. No switch with a discharge gap of at least ten seconds had a qualifying persistent conflict. Starting from the unchanged baseline and ignoring only the cutoff gives these first opportunities.

| Rule | Second | Light | Observation |
|---|---:|---|---|
| Traffic | 2141 | J1 | Pressure 55, 41 seconds beyond cutoff |
| Warning | 2637 | J2 | 40 seconds without discharge, 51 seconds of conflict overlap |

The warning came 11 seconds before the retrospective J2 onset at 2648. A vehicle still exited at 2647. All three original branches left 430 unfinished. Neither late action was executed. Whether either would have prevented the failure remains unknown.

## 1834 and 1840 — What was observable at second 789?

Both J2 signals were switching from phase 2 at age 30. Both had the same two occupied internal paths (:J2_11_0 and :J2_14_0), internal stays of 47 and 27 seconds, identical approach queues (25, 23, 25, 23 in −E4, −E5, −E6, E1 order) and five J2 exits over the preceding minute. The original controller would switch. The warning extended this green to 60 seconds.

| Observable | 1834 | 1840 |
|---|---:|---:|
| Seconds without J2 exit | 27 | 26 |
| Vehicles present on E1 toward J2 | 34 | 36 |
| Halted on reverse connector toward J1 | 27 | 26 |
| Scaled pressure advantage | 27 | 26 |
| J1 exits in preceding minute | 24 | 26 |
| Network halted | 168 | 167 |

The J2 state vectors differ only in E1 vehicle count and three downstream aggregates reflecting one additional halted vehicle on the reverse connector. J1's occupied internal paths also differed. These differences are candidate inputs, not evidence that a one-vehicle threshold separates safe and harmful extensions.

## What happened afterward?

| J2 exit counts, original → extension | 1834 | 1840 |
|---|---:|---:|
| Next 30 s | 2 → 6 | 3 → 5 |
| Next 60 s | 10 → 10 | 13 → 7 |
| Next 300 s | 87 → 77 | 87 → 84 |
| Through second 1500 | 234 → 219 | 194 → 208 |

Neither original pair remained lodged. Both initial vehicle/lane pairs were absent by 807 on 1834 in both arms, and by 805 versus 812 on 1840. On 1834 the extension initially improved discharge but a different four-vehicle group became stuck at 1762, leaving 758 unfinished. The original cleared at 3714. On 1840 the extension initially reduced minute-long throughput yet cleared at 3542. The original lost discharge after 3472, reached the persistence label at 3499 and left 36 unfinished. The traffic policy also cleared both traces with different intervention times.

The paired runs isolate the consequence of forcing an extension under the frozen continuation. They cannot isolate which later arrival, turn conflict or policy response produced the eventual lock. The delays from action to failed-branch onset were 973 and 2710 seconds. A short-window discharge gain is a poor guide in these two cases. Cross-trace differences are observational and these cases were selected for their outcomes.

## Recommended next experiment

First replay only 1833 with the cutoff lifted separately for each controller, using its own first qualifying opportunity. Compare clearance, incomplete vehicles, delay and worst approach against the stored baseline. This directly tests whether the cutoff mattered. Do not tune a detector on these three cases.

## Verification

Run the following command from Traffic-RL-v2.

    .\.venv\Scripts\python.exe -m research.phase32.audit

Base 0bbefba. Read nine saved Phase 31 branches. Verified recorded hashes, the J2 decision clock, all first triggers against recorded actions and final persistence labels from logs. The interval state file is outside the saved hash list. Its clock and queue values were checked against the logs. Flow counts are local exit observations, not completed trips. Windows in flow.csv include steps ending after start through end. The entry point passed and 116 legacy hashes matched. No replay, fitting, full test suite rerun or final traffic access.
