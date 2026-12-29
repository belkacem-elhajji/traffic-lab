# Experiment history

See the [README](README.md) for the current setup, replays and audited results. These historical commands document the development experiments. Some depend on local archives excluded from this release.

## Phase 3

Read [the paired comparison](docs/PHASE3.md) and [trace-level data](results/phase3.csv).

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m research.pilot --workers 4
.\.venv\Scripts\python.exe -m research.pilot --workers 4 --extended
.\.venv\Scripts\python.exe -m research.audit_pilot runs/<standard-folder> runs/<extended-folder>
```

Replace the two example paths with the folders printed by the pilots. The standard command intentionally exits nonzero when demand remains at second 2,100. Run the extended command separately. The audit checks matched inputs and shared log prefixes, then exports a fresh CSV under runs. The CSV reports extended metrics alongside standard_status and unfinished_2100. Each pilot retains plan.json, pilot.json and individual manifests, signals, queues, SUMO logs and trips.

## Phase 4

See [checkpoint analysis and agent design](docs/PHASE4.md) and [shadow summary](results/phase4-weights.json). For a clean Python 3.12 environment use the following commands. The checkpoint audit additionally requires the original private inventory in legacy/manifest.json and matching local originals.

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-phase4.txt
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m research.checkpoints
.\.venv\Scripts\python.exe -m research.preflight
```

These checks perform no optimization. Preflight runs the scripted parity gate and a frozen random policy on the debug fixture only.

## Phase 5

Run from the repository root with the Phase 4 requirements installed. The preflight task performs no optimization.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m research.preflight
.\.venv\Scripts\python.exe -m research.train
.\.venv\Scripts\python.exe -m research.reporting.phase5 runs/<phase5-folder>
.\.venv\Scripts\python.exe -m research.reporting.dashboard runs/<phase5-analysis-folder>
```

Use the printed folder names. Each campaign creates a fresh local folder with the plan, route XML, per-run manifests, SUMO evidence, replay intervals, seed checkpoints and completion record. The analysis command requires a full five-seed campaign. It verifies run counts, pairing, weight continuity, warm-up, validation freeze and failures before producing four CSV files. The dashboard command writes a standalone pilot.html there once.

To continue one seed from an original local checkpoint, use `python -m research.train --resume runs/<phase5-folder>/seed-11-ep-20.pt` in the activated environment. This writes a new continuation folder, reads the original plan and traffic files, resumes after episode 20 and runs validation with that seed and the three baselines. It does not modify or complete the original campaign. Use only locally generated trusted checkpoints. The loader uses restricted weights-only mode and checks the plan hash. Keep the original simulator inputs and research source unchanged for replay.

A completed process means that all scheduled simulations were attempted. Inspect complete.json for failed episodes. The pilot preserves timeouts without assigning a delay score and stops on integrity failures, collisions or teleports. The budget guard checks elapsed wall time before each launch. Final test data remains sealed.

Read [Phase 5 findings](docs/PHASE5.md) and [validation results](results/phase5/validation.csv). To make a compact policy export run `python -m research.reporting.export_models runs/<phase5-folder> runs/<phase5-analysis-folder>` in the activated environment after analysis. The export validates all online tensors against the frozen evaluation hashes and omits optimizer and replay data.

## Phase 6

Read [the controlled comparison](docs/PHASE6.md). From the repository root with the Phase 4 requirements installed, the following commands reproduce the bounded pilot and export a fresh analysis. The pilot command starts training. Use the actual printed directory names in the other commands.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m research.phase6.pilot
.\.venv\Scripts\python.exe -m research.phase6.report runs/<phase6-folder>
.\.venv\Scripts\python.exe -m research.phase6.probe runs/<phase6-folder> runs/<analysis6-folder>
```

The runner uses five single-threaded CPU training workers and one shared route plan. The 345-second per-seed guard covers both training arms, with a pre-launch margin and checks between optimization steps. Failed service episodes remain in their manifests. Training checkpoints use the Phase 5 Pair format with the interval identified by the parent folder. Do not resume them with the Phase 5 schedule. The probe reads local checkpoints in restricted mode and exports policy tensors without replay or optimizer data.

## Phase 7

[Read the frozen-policy diagnosis](docs/PHASE7.md). These commands perform no training. The diagnostic requires the original local Phase 6 run named in research/phase7/branches.py. Replace the placeholders with the fresh folder names printed by the first two analysis commands.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m research.phase7.branches
.\.venv\Scripts\python.exe -m research.phase7.report runs/<phase7-folder>
.\.venv\Scripts\python.exe -m research.phase7.lookahead runs/<phase7-folder> runs/<analysis7-folder>
```

The first analysis command verifies parity and replays one legal intervention per validation trace and checkpoint pair. The report reconstructs realized reward from raw queues and vehicle departure records. The last command adds elapsed-window estimates to the fresh analysis folder. Positive reward gaps favor switching. Negative delay differences favor switching.

## Phase 8

Read [the 120-second comparison](docs/PHASE8.md). The matching one-step control and random warm-up checkpoints must be available locally in runs/phase6-w2kt_cl7. The pilot command starts new training. The report and minimum-cycle diagnostic perform no optimization. Replace the placeholder with the pilot directory printed by the training command.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m research.phase8.pilot
.\.venv\Scripts\python.exe -m research.phase8.report runs/<phase8-folder>
.\.venv\Scripts\python.exe -m research.phase8.minimum runs/<phase8-folder>
```

The report creates a separate analysis folder with CSV evidence and a policy archive. The diagnostic writes fixed30.csv into a new fixed30 run. Phase 8 replay contains elapsed-time returns. Do not mix it with one-decision replay or use the Phase 5 continuation command.

## Phase 9 frozen diagnostics

See [the investigation](docs/PHASE9.md) and [summary tables](results/phase9). Run from the repository root with the archived runs phase8-mj18vhrc and phase6-w2kt_cl7 intact. Substitute the newly printed output directories for the two example arguments on the last line.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m research.phase9.sensitivity
.\.venv\Scripts\python.exe -m research.phase9.exploration
.\.venv\Scripts\python.exe -m research.phase9.report runs/phase9-4w2bgu5z runs/exploration9-ty365qj4
```

The observation bank in bank.json stores regime, junction, phase, trace, source copy interval, source seed, probe and the two state vectors in order. observed.csv groups original choices and sensitivity.csv records matched comparisons by trace. windows.csv describes intermediate decisions and draws.csv counts replay exposure. See seed_by_regime.csv for action margins and sensitivity. These scripts only analyze existing evidence.

## Phase 10 greedy trace cuts

Read [the controlled pilot](docs/PHASE10.md). The first command checks the implementation. The second runs new training and requires explicit approval for a repeat. The third analyzes a finished run without optimization. Replace the example run name to analyze a repeat.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m research.phase10.pilot
.\.venv\Scripts\python.exe -m research.phase10.report runs/phase10-sa3b9ayn
```

Keep runs/phase6-w2kt_cl7, runs/phase8-mj18vhrc, runs/fixed30-mzk17zby and runs/phase9-4w2bgu5z intact. Use the same Windows environment and line endings for source hash checks. The pilot opens the 15-episode prefixes and verifies original file hashes before training. Each new run has its own directory. Each analysis exports frozen online weights by copy interval and seed, plus the paired audit tables. Use only trusted weights with torch.load(weights_only=True, map_location="cpu") and strict loading of J1 and J2 into research.ddqn.Agent.online. The episode 20, 25 and 30 checkpoints store optimizer and nominal replay. The transient prefix tables for trace cutting require the original decision intervals and warm-up to reconstruct. Do not resume with the Phase 5 continuation command.

## Phase 11 offline target diagnostics

See [the diagnosis](docs/PHASE11.md) and results/phase11. Keep the archived Phase 6, 8 and 10 runs, runs/phase7-3a3l3aem and runs/analysis7-8lsy9f95 intact. From the project root substitute the newly printed folder names for the examples below. The bootstrap command adds a new CSV to the fresh analysis folder. All three commands are offline.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m research.phase11.pilot
.\.venv\Scripts\python.exe -m research.phase11.report runs/phase11-zqvnvouq
.\.venv\Scripts\python.exe -m research.phase11.bootstrap runs/phase11-zqvnvouq runs/analysis11-iipheo8s
```

In targets.csv version identifies the critic phase, source the original branch seed, seed the receiving critic and donor the cut provider. Positive gaps favor switching. matched.csv restricts to identical source and critic seeds. crossed.csv uses all critics within a target period. Rows labeled all aggregate the named dimensions. Agreement is a fraction and switch_pct is a percentage. errors.csv retains wrong signs and unfinished pairs. In replay.csv partners counts eligible symmetric swaps. Full training trajectories and checkpoints remain in the original run folders.

## Phase 12 frozen own-policy validation

Read [the findings](docs/PHASE12.md). Use the archived runs referenced by research.phase11.pilot, runs/phase11-zqvnvouq/audit.json and the unchanged local SUMO installation. All commands are evaluation only. The pilot creates a new run directory. The audit creates a fresh analysis directory. Pass that new directory to both summary modules. Substitute the newly printed names for the examples below when reproducing.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m research.phase12.pilot
.\.venv\Scripts\python.exe -m research.phase12.audit runs/phase12-_ls4rr_5
.\.venv\Scripts\python.exe -m research.phase12.report runs/<analysis12-folder>
.\.venv\Scripts\python.exe -m research.phase12.decompose runs/<analysis12-folder>
```

In arms.csv action 0 holds and 1 switches. Greedy marks the action preferred by the online model. In pairs.csv all gaps are switch minus hold. The boot and tail columns express estimated and realized future rewards discounted back to the intervention. For absolute endpoint values compare target or online with remainder in arms.csv. In summary.csv agree and delay_correct are counts. Percentages in the traffic tables are already scaled by 100. The greedy traffic comparisons use the natural branch of each pair. The two extra modules produce uncertainty estimates and a decomposition of paired errors into common and differential components.

## Phase 13 checkpoint drift, replay and reward audit

Read [the findings](docs/PHASE13.md). The four offline modules below read preserved Phase 6, 8, 10 and 12 archives and local legacy hashes. They do not execute SUMO or optimizer updates. Substitute the newly printed output folders in the last command, in replay, reward and paired order.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m research.phase13.replay
.\.venv\Scripts\python.exe -m research.phase13.reward
.\.venv\Scripts\python.exe -m research.phase13.paired
.\.venv\Scripts\python.exe -m research.phase13.report runs/phase13-9fbngrpt runs/reward13-uqmfjsuw runs/paired13-1bb09h9m
```

In checkpoints.csv version identifies the frozen critic and origin the source of the input. All margins are switch minus hold. In exposure.csv behavior comes before that episode's updates, replay draws after the rollout. Hold percentages are averaged over junction networks for replay and pooled over eligible decisions for observed behavior. initial.csv collapses identical first samples across schedules and versions. reward_summary.csv uses sign agreement with lower trip delay. uncertainty.csv uses fractions for binary effects. All labels marked all aggregate over that field.

## Phase 14 controlled 150-update replay comparison

Read [the findings](docs/PHASE14.md). The pilot command performs 150 new optimization steps per network. Only repeat with approval. The report is frozen analysis. Preserve the Phase 6, 8, 9, 10 and 12 runs and use the same environment and file line endings for hash checks. Replace the example pilot directory with the fresh path for a repeat.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m research.phase14.pilot
.\.venv\Scripts\python.exe -m research.phase14.report runs/phase14-n0ywfxfo
```

A is the original 120-second return, B applies immediate greedy cuts and C delays cuts until at least 120 seconds with a nominal endpoint at 240. In lengths.csv through identifies the end of each disjoint update block. Extended denotes passing the earliest eligible trace endpoint for B or C. Scores give individual frozen decisions. In effects.csv hold_pp is left minus right in percentage points, different is a fraction. In summary.csv period refers to the source state when present. Snapshots are indexed by arm, seed, junction and update. Use weights_only=True, map_location="cpu" and strict loading into research.ddqn.Agent.online. Snapshot files include optimizer and RNG state. Replay is reconstructed from the preserved episode-15 prefix and episode-16 interval files.

## Phase 15 matched replay through update 750

See [results and interpretation](docs/PHASE15.md). Preserve prior archived runs including Phase 14. The pilot performs additional optimization and requires approval to repeat. The other commands only evaluate frozen policies. Substitute the newly printed pilot and validation paths for the example paths when reproducing.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m research.phase15.pilot
.\.venv\Scripts\python.exe -m research.phase15.report runs/phase15-ndty5jdt
.\.venv\Scripts\python.exe -m research.phase15.validate runs/phase15-ndty5jdt
.\.venv\Scripts\python.exe -m research.phase15.signals runs/validation15-al99x1md
.\.venv\Scripts\python.exe -m research.phase15.context
```

A and C resume at 150. D starts from the original weights. Raw files include the matched prefix logs and full draw tensors. Use trusted torch.load with weights_only=True, map_location="cpu" and strict network loading. The timecourse table uses changes in free actions under controlled edits. The actions table counts free choices on simulated trajectories. Tables named archived refer to the secondary Phase 8 comparison. Service metrics compare against the original Phase 12 baseline runs on the same demand.

## Phase 16 — frozen decision audit

See [the report](docs/PHASE16.md) and results/phase16. Keep the archived runs from Phases 6, 8, 10, 12 and 15 available. From the project root run the following in PowerShell. Substitute newly printed run directories on repeat. The first two research commands run frozen SUMO evaluations. The remaining analysis is offline.

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests
.\.venv\Scripts\python.exe -m research.phase16.branches
.\.venv\Scripts\python.exe -m research.phase16.own
.\.venv\Scripts\python.exe -m research.phase16.measure runs/phase16-63p_njgs runs/own16-k7e17i2k
.\.venv\Scripts\python.exe -m research.phase16.report runs/analysis16-csi6nagc
.\.venv\Scripts\python.exe -m research.phase16.hidden runs/analysis16-csi6nagc
```

## Phase 17 — congestion-balanced replay

See [Phase 17](docs/PHASE17.md). Requires archived Phase 8/10 sources, Phase 9 probe bank, Phase 12 validation references and Phase 15 training and validation records. Replace run names with newly printed folders when repeating. The balanced path samples existing starts and the uniform path must reproduce A exactly.

    .\.venv\Scripts\python.exe -m unittest discover -s tests
    .\.venv\Scripts\python.exe -m research.phase17.pilot
    .\.venv\Scripts\python.exe -m research.phase17.validate runs/phase17-5iba1vb7
    .\.venv\Scripts\python.exe -m research.phase17.report runs/phase17-5iba1vb7 runs/validation17-kz5ilfk4

## Phase 18 — paired reward audit

See [Phase 18](docs/PHASE18.md) and results/phase18. Keep the archived Phase 6 training routes and Phase 16 training bank. Use the new pilot folder printed on repeat for both offline commands.

    .\.venv\Scripts\python.exe -m unittest discover -s tests
    .\.venv\Scripts\python.exe -m research.phase18.pilot
    .\.venv\Scripts\python.exe -m research.phase18.report runs/phase18-fjk1htiz
    .\.venv\Scripts\python.exe -m research.phase18.censor runs/phase18-fjk1htiz

## Phase 19 — frozen bootstrap audit

See [Phase 19](docs/PHASE19.md) and results/phase19. Keep Phase 15 and 17 checkpoints and Phase 18 histories and return tables. Replace the audit folder with the newly printed folder on repeat.

    .\.venv\Scripts\python.exe -m unittest discover -s tests
    .\.venv\Scripts\python.exe -m research.phase19.audit
    .\.venv\Scripts\python.exe -m research.phase19.report runs/phase19-xz2jhy6l

## Phase 20 — continuation under frozen agents

See [Phase 20](docs/PHASE20.md) and results/phase20. Requires the prior local Phase 6 training routes, Phase 15 and 17 snapshots, Phase 18 histories and Phase 19 tables. From the project root substitute the new printed directories on repeat. Each command writes to a new run directory. To reuse recorded simulations start at the audit command. The viewer is a standalone local HTML file.

    .\.venv\Scripts\python.exe -m unittest discover -s tests
    .\.venv\Scripts\python.exe -m research.phase20.pilot
    .\.venv\Scripts\python.exe -m research.phase20.audit runs/phase20-w5zkyltc
    .\.venv\Scripts\python.exe -m research.phase20.report runs/audit20-fpz6o491
    .\.venv\Scripts\python.exe -m research.phase20.view runs/audit20-fpz6o491

The audit can also run with --live after the pilot starts. It waits for completed assignments and checks the final manifest before publishing its tables.

## Phase 21 — offline reward selection

See [Phase 21](docs/PHASE21.md) and results/phase21. Uses archived Phase 18 routes and Phase 20 rollouts, audit and comparison. Substitute new printed folders when rerunning.

    .\.venv\Scripts\python.exe -m unittest discover -s tests
    .\.venv\Scripts\python.exe -m research.phase21.score
    .\.venv\Scripts\python.exe -m research.phase21.report runs/phase21-ouzb891v
    .\.venv\Scripts\python.exe -m research.phase21.sensitivity runs/phase21-ouzb891v
    .\.venv\Scripts\python.exe -m research.phase21.extended runs/phase21-ouzb891v
    .\.venv\Scripts\python.exe -m research.phase21.report runs/expanded21-7x3cq0k9

## Phase 22 — replay readiness

See [Phase 22](docs/PHASE22.md) and results/phase22. Keep prior local training runs and snapshots. Substitute the newly printed audit directory on repeat.

    .\.venv\Scripts\python.exe -m unittest discover -s tests
    .\.venv\Scripts\python.exe -m research.phase22.audit
    .\.venv\Scripts\python.exe -m research.phase22.report runs/phase22-talkp3ca
    .\.venv\Scripts\python.exe -m research.phase22.overlap runs/phase22-talkp3ca

## Phase 23 — fresh paired replay

See [Phase 23](docs/PHASE23.md), [portable data format](docs/PHASE23-DATA.md) and results/phase23. Keep the saved Phase 15 and 17 snapshots. Use the new printed folders on repeat. To verify the existing export, run the final command alone.

    .\.venv\Scripts\python.exe -m unittest discover -s tests
    .\.venv\Scripts\python.exe -m research.phase23.collect
    .\.venv\Scripts\python.exe -m research.phase23.audit runs/phase23-mei7hh3o
    .\.venv\Scripts\python.exe -m research.phase23.report runs/dataset23-56k6wu4m
    .\.venv\Scripts\python.exe -m research.phase23.loader runs/dataset23-56k6wu4m

## Phase 24 — frozen continuation sensitivity

See [Phase 24](docs/PHASE24.md) and results/phase24. Retain Phase 23 and substitute newly printed directories on repeat.

    .\.venv\Scripts\python.exe -m unittest discover -s tests
    .\.venv\Scripts\python.exe -m research.phase24.collect
    .\.venv\Scripts\python.exe -m research.phase24.audit runs/phase24-5z94lei7 reference
    .\.venv\Scripts\python.exe -m research.phase24.audit runs/phase24-5z94lei7 alternative
    .\.venv\Scripts\python.exe -m research.phase24.report runs/dataset24-reference-sw_tchea
    .\.venv\Scripts\python.exe -m research.phase24.report runs/dataset24-alternative-rjsd3y8i
    .\.venv\Scripts\python.exe -m research.phase24.compare runs/phase24-5z94lei7 runs/dataset24-reference-sw_tchea runs/dataset24-alternative-rjsd3y8i runs/dataset23-56k6wu4m

## Phase 25 — J1 gridlock diagnosis

See [Phase 25](docs/PHASE25.md) and results/phase25. Substitute the newly printed run directories on repeat.

    .\.venv\Scripts\python.exe -m research.phase25.replay
    .\.venv\Scripts\python.exe -m research.phase25.probe
    .\.venv\Scripts\python.exe -m research.phase25.audit runs/phase25-1gt2yilf runs/timing25-2zxaf5mz

## Phase 26 — early gridlock warning

See [Phase 26](docs/PHASE26.md) and results/phase26. Use newly printed directories on repeat.

    .\.venv\Scripts\python.exe -m research.phase26.collect
    .\.venv\Scripts\python.exe -m research.phase26.audit runs/phase26-p8dcaet9
    .\.venv\Scripts\python.exe -m research.phase26.probe
    .\.venv\Scripts\python.exe -m research.phase26.overlap runs/audit26-lyz6hhos

## Phase 27 — fresh surge warning evaluation

See [Phase 27](docs/PHASE27.md) and results/phase27. Substitute new printed paths on repeat.

    .\.venv\Scripts\python.exe -m research.phase27.collect
    .\.venv\Scripts\python.exe -m research.phase27.audit runs/phase27-27stxiwr
    .\.venv\Scripts\python.exe -m research.phase27.mirror runs/phase27-27stxiwr

## Phase 28 — continuous monitoring at both junctions

See [Phase 28](docs/PHASE28.md) and results/phase28. Substitute newly printed directories on repeat.

    .\.venv\Scripts\python.exe -m research.phase28.dev
    .\.venv\Scripts\python.exe -m research.phase28.collect
    .\.venv\Scripts\python.exe -m research.phase28.audit runs/dev28-223vk9as
    .\.venv\Scripts\python.exe -m research.phase28.audit runs/phase28-wfmdief6
    .\.venv\Scripts\python.exe -m research.phase28.timing runs/dev28-223vk9as runs/audit28-8t31ib4o
    .\.venv\Scripts\python.exe -m research.phase28.timing runs/phase28-wfmdief6 runs/audit28-p3noduv1

## Phase 29 — one-time timing changes

See [Phase 29](docs/PHASE29.md) and results/phase29. Substitute new printed paths on repeat.

    .\.venv\Scripts\python.exe -m research.phase29.collect
    .\.venv\Scripts\python.exe -m research.phase29.audit runs/phase29-pa9ppu7_

## Phase 30 — warning versus matched non-alert timing

See [Phase 30](docs/PHASE30.md) and results/phase30. Substitute fresh run directories on repeat.

    .\.venv\Scripts\python.exe -m research.phase30.collect
    .\.venv\Scripts\python.exe -m research.phase30.audit runs/phase30-p6jivue8
    .\.venv\Scripts\python.exe -m research.phase30.sensitivity runs/audit30-4mntx77o

## Phase 31 — prospective controller comparison

See [Phase 31](docs/PHASE31.md) and results/phase31. Use the newly printed directories on repeat.

    .\.venv\Scripts\python.exe -m research.phase31.calibrate
    .\.venv\Scripts\python.exe -m research.phase31.collect
    .\.venv\Scripts\python.exe -m research.phase31.audit runs/phase31-cgjepsnj
    .\.venv\Scripts\python.exe -m research.phase31.overlap runs/phase31-cgjepsnj runs/audit31-qlrvqit_
    .\.venv\Scripts\python.exe -m research.phase31.viewer runs/audit31-qlrvqit_

## Phase 32 — three-trace offline diagnosis

See [Phase 32](docs/PHASE32.md) and results/phase32.

    .\.venv\Scripts\python.exe -m research.phase32.audit

## Phase 33 — trace 1833 without the intervention cutoff

See [Phase 33](docs/PHASE33.md) and results/phase33.

    .\.venv\Scripts\python.exe -m research.phase33.pilot

## Phase 34 — paired eligibility windows

See [Phase 34](docs/PHASE34.md) and results/phase34. Use newly printed directories on repeat.

    .\.venv\Scripts\python.exe -m research.phase34.collect
    .\.venv\Scripts\python.exe -m research.phase34.audit runs/phase34-37r63fkb
    .\.venv\Scripts\python.exe -m research.phase34.detail runs/audit34-loj9np0r

## Phase 35 — extension removal and delay accounting

See [Phase 35](docs/PHASE35.md) and results/phase35. Substitute the printed directory on repeat.

    .\.venv\Scripts\python.exe -m research.phase35.replay
    .\.venv\Scripts\python.exe -m research.phase35.audit runs/phase35-smi71s24

## Phase 36 — green extension durations

See [Phase 36](docs/PHASE36.md) and results/phase36. Substitute fresh run directories on repeat.

    .\.venv\Scripts\python.exe -m research.phase36.collect
    .\.venv\Scripts\python.exe -m research.phase36.audit runs/phase36-k9i14l20
    .\.venv\Scripts\python.exe -m research.phase36.matrix runs/audit36-3c356zgu

## Phase 37 — prospective online extensions

See [Phase 37](docs/PHASE37.md) and results/phase37. Substitute the newly printed directory on repeat.

    .\.venv\Scripts\python.exe -m research.phase37.collect
    .\.venv\Scripts\python.exe -m research.phase37.audit runs/phase37-qvkiju0i
    .\.venv\Scripts\python.exe -m research.phase37.pending runs/phase37-qvkiju0i
    .\.venv\Scripts\python.exe -m unittest discover -s tests

## Phase 38 — J2 conflict diagnosis

See [Phase 38](docs/PHASE38.md) and results/phase38. Requires archived Phase 37 runs.

    .\.venv\Scripts\python.exe -m research.phase38.diagnose
    .\.venv\Scripts\python.exe -m research.phase38.locks

## Phase 39 — warning lead time

See [Phase 39](docs/PHASE39.md) and results/phase39. Requires Phase 28 and 37 archives. Substitute the newly printed folder on repeat.

    .\.venv\Scripts\python.exe -m research.phase39.diagnose
    .\.venv\Scripts\python.exe -m research.phase39.match runs/phase39-a94_pjkw

## Phase 40 — shared Double DQN with green durations

See [Phase 40](docs/PHASE40.md) and results/phase40. The first command trains five new models. The other two analyze existing runs. Substitute the newly printed folder on repeat.

    .\.venv\Scripts\python.exe -m research.phase40.pilot
    .\.venv\Scripts\python.exe -m research.phase40.audit runs/phase40-1o3x881c
    .\.venv\Scripts\python.exe -m research.phase40.probe runs/phase40-1o3x881c

## Phase 41 — matched reward comparison

See [Phase 41](docs/PHASE41.md) and results/phase41. First command trains 15 new models using Phase 40 routes. Substitute fresh output folders on repeat.

    .\.venv\Scripts\python.exe -m research.phase41.pilot
    .\.venv\Scripts\python.exe -m research.phase41.audit runs/phase41-_pi01e6r
    .\.venv\Scripts\python.exe -m research.phase41.detail runs/phase41-_pi01e6r runs/audit41-ku8zra8n

## Phase 42 — frozen B versus duration-matched pressure

See [Phase 42](docs/PHASE42.md) and results/phase42. Requires Phase 41 archives. Substitute the newly printed folder on repeat.

    .\.venv\Scripts\python.exe -m research.phase42.pilot
    .\.venv\Scripts\python.exe -m research.phase42.audit runs/phase42-qkcwqua3

## Phase 43 — J1 correction and side-road service

See [Phase 43](docs/PHASE43.md) and results/phase43. Requires Phase 41 B archives. Substitute newly printed directories on repeat.

    .\.venv\Scripts\python.exe -m research.phase43.pilot
    .\.venv\Scripts\python.exe -m research.phase43.audit runs/phase43-48q4idyx
    .\.venv\Scripts\python.exe -m research.phase43.report runs/audit43-s85tocmo
    .\.venv\Scripts\python.exe -m research.phase43.vehicles runs/phase43-48q4idyx runs/audit43-s85tocmo

## Phase 44 — 2702 replay and J1 guard

See [Phase 44](docs/PHASE44.md) and results/phase44. Requires Phase 41 B and Phase 43 archives. Substitute fresh output folders on repeat.

    .\.venv\Scripts\python.exe -m research.phase44.pilot
    .\.venv\Scripts\python.exe -m research.phase44.diagnose
    .\.venv\Scripts\python.exe -m research.phase44.audit runs/phase44-_u7lv63x
    .\.venv\Scripts\python.exe -m research.phase44.report runs/audit44-_uzsj8hn
    .\.venv\Scripts\python.exe -m research.phase44.detail runs/phase44-_u7lv63x runs/diagnose44-om11ld4z
    .\.venv\Scripts\python.exe -m unittest discover -s tests

## Phase 45 — J1 relative demand and entry backlog

See [Phase 45](docs/PHASE45.md) and results/phase45. Requires local Phase 41 checkpoints and Phase 44 archive. Substitute newly printed run directories on repeat.

    .\.venv\Scripts\python.exe -m research.phase45.offline
    .\.venv\Scripts\python.exe -m research.phase45.pilot
    .\.venv\Scripts\python.exe -m research.phase45.audit runs/phase45-3061muuf
    .\.venv\Scripts\python.exe -m research.phase45.report runs/audit45-u9xqsywj
    .\.venv\Scripts\python.exe -m research.phase45.coverage runs/phase45-3061muuf
    .\.venv\Scripts\python.exe -m unittest discover -s tests

## Phase 46 — matched J1 decisions

See [Phase 46](docs/PHASE46.md) and results/phase46. Requires local Phase 41 B checkpoints and Phase 45 raw archive. Use the newly printed pilot folder on repeat.

    .\.venv\Scripts\python.exe -m research.phase46.pilot
    .\.venv\Scripts\python.exe -m research.phase46.report runs/phase46-nmzeib14
    .\.venv\Scripts\python.exe -m unittest discover -s tests

## Phase 47 — training readiness

See [Phase 47](docs/PHASE47.md). Substitute the newly printed check directory on repeat. The readiness audit needs the local Phase 41 archive.

    .\.venv\Scripts\python.exe -m research.phase47.pilot
    .\.venv\Scripts\python.exe -m research.phase47.readiness runs/check47-or4uecit
    .\.venv\Scripts\python.exe -m research.phase47.exercise
    .\.venv\Scripts\python.exe -m unittest discover -s tests

For Phase 48 only, after training approval, use the explicit campaign flag.

    .\.venv\Scripts\python.exe -m research.phase47.pilot --campaign

## Phase 48 — five-seed comparison

See [Phase 48](docs/PHASE48.md) and results/phase48. The first command trains five models. To analyze existing results use only the last three. Substitute freshly printed folders on repeat. Requires the local Phase 41 archive.

    .\.venv\Scripts\python.exe -m research.phase47.pilot --campaign
    .\.venv\Scripts\python.exe -m research.phase48.audit runs/phase48-82jsx38n
    .\.venv\Scripts\python.exe -m research.phase48.probe runs/phase48-82jsx38n
    .\.venv\Scripts\python.exe -m research.phase48.report runs/audit48-35s6gvwe

## Phase 49 — hybrid pressure and Double DQN

See [Phase 49](docs/PHASE49.md). Requires local Phase 41 reference archive. First command trains. To analyze existing results use the last three. Substitute printed folders on repeat.

    .\.venv\Scripts\python.exe -m research.phase49.pilot --campaign
    .\.venv\Scripts\python.exe -m research.phase49.audit runs/phase49-iy91jt_l
    .\.venv\Scripts\python.exe -m research.phase49.probe runs/phase49-iy91jt_l
    .\.venv\Scripts\python.exe -m research.phase49.report runs/audit49-v3x5lu4h
