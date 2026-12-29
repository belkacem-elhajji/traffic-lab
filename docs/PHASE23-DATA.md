# Phase 23 paired replay • Training traffic only

Extract this directory as a unit. Python 3.12 and the standard library suffice to read and check the exported data. No network or checkpoint is loaded.

    python loader.py .

The verifier reads manifest.json, validates SHA-256 digests and independently recomputes every legal endpoint, duration, observed return and continuation coefficient for accepted branches. It raises an error on inconsistent inputs.

## Read pairs in Python

Run from this directory. The iterator named batches yields one intact two-action pair at a time. Its name does not imply a particular optimizer batch size.

    from loader import pairs, batches

    for hold, switch in batches(".", light="J1", variant="discounted"):
        assert hold["pair"] == switch["pair"]
        assert hold["state"] == switch["state"]

    development = list(pairs(".", leave_out=0))
    omitted = list(pairs(".", leave_out=0, held=True))
    assert not {x["trace"] for x in development} & {x["trace"] for x in omitted}

Five optional grouped folds divide traffic traces, keeping both actions and both junctions of the trace together. These are exploratory partitions of training demand. Use separate validation traffic to evaluate future policies.

## Data contract

- pairs.jsonl has one shared starting state per line, followed by HOLD (action 0) and SWITCH (action 1). The key is the trace number and intervened junction. Time t is in simulated seconds. State is the local observation. Snapshot is the SHA-256 of the SUMO saved state XML root before applying the decision. Each intervention intentionally includes both actions. A 50/50 sampling balance is not the propensity of the greedy controller.
- State holds four incoming lane triples in phase order 0 then 2, sorted within phase. Each triple is stopped count / 40, present count / 40 and mean downstream queue / 40. The final three components are phase-0 and phase-2 indicators and (green age minus 30) / 30. States at free decisions permit both actions.
- Windows contain reward (observed prefix only), seconds, terminal, bootstrap (zero at termination, otherwise gamma raised to actual seconds), next_state (null at terminal), and intermediate (number of subsequent intervened-light decisions strictly inside the window). Use reward + bootstrap times the appropriate future estimate, never discount twice. Never attach a value from a differently scaled reward. Outcomes and labels from the future must not enter the state.
- Variants are original (stopped + pending, gamma .995, minimum 120 s), duration (same, 1800 s), reward (outstanding, .995, 1800 s), discounted (outstanding, .9995, 1800 s) and undiscounted (outstanding, 1, 1800 s). Exact clock cutoffs are not legal training endpoints unless a free choice occurs then. No extra scale divisor is applied.
- Each sequences/*.json.gz contains the initial observation and action, then choices at both signals as [absolute second, state, action] strictly after the intervention. Counts are per-second nonnegative integers from the first second following the action through end, indexed from zero. Queue includes stopped and pending. Outstanding includes all due but unfinished vehicles. Convert each cost to reward by negating and dividing by 100. Do not concatenate branches or treat intermediate states as independently paired.
- Delay is mean timeLoss plus departDelay in seconds per scheduled vehicle through clearance. Completion is the percent arrived at the demand horizon. Excluded records, if any, are in excluded.jsonl. service.csv and quality/ contain diagnostics. An empty excluded file means no rejected pairs. The manifest hashes the replay evidence. Loader, quality summaries and documentation are separate from that hash list.
- Frozen continuation uses Phase 15 A seed 11, update 750. The other junction stays greedy throughout. The intervened junction uses a scheduled age until the designated congestion state, then takes the forced action, then follows its frozen greedy network. There is no random exploration. This distribution is specific to those weights. Check divergence whenever the continuation changes.
