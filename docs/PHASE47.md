# Phase 47 — Training readiness

The redesigned agent is ready for a bounded comparison. There are no learned Phase 47 weights or claims of improvement. Keep B as the reference. Source is under research/phase47 and compact evidence under results/phase47.

## Joint redesign

**State.** The 74 inputs comprise four ordered approaches with 14 features each, 16 shared context features from Phase 40 and two green versus red demand balances. Each approach includes halted and moving counts, 30 s queue trend, mean and maximum downstream queue, moving vehicles in four time-to-stop-line bins, 15 and 120 s requests, pending entry count, rolling 120 s mean queue and an external-entry flag. Context retains pressure, connector conditions, peer signal and queues, network backlog and throughput. The plan records exact order. The same model serves both junctions.

Each time estimate uses current remaining lane length divided by speed for vehicles moving at least 0.1 m/s. Upper bounds are 5, 10, 15 and 30 s. Slower or more distant vehicles have no bin. These are estimates under constant speed. They omit future acceleration, blocking and turn choice. Past scheduled requests use [t−window,t) and departures observed before t. Internal connectors have no external requests. No future arrival labels or scenario identifiers enter the model. The simulator supplies upstream request counts that would require real measurements elsewhere.

**Reward.** B's duration normalization remains because varying green lengths otherwise change accumulated costs mechanically. Per junction and second the cost is (outstanding network vehicles + 2 × local halted count + 2 × worst persistent queue) / 10000. Outstanding includes vehicles waiting to enter. The persistent term is the largest across local lanes of the smaller of current halted count and trailing 120 s mean, using available history initially. A lane that clears stops contributing immediately. This heuristic may favor a large main-road queue. It cannot guarantee fairness or measure individual waiting times.

For each decision interval, sum negative costs discounted per second at 0.9995 and multiply by (1−γ^33)/(1−γ^duration). Apply B's terminal timeout penalty separately at 6,000 s. Bootstrap at γ^duration only for nonterminal transitions. The 120 s queue history is an observation and reward statistic. Replay uses one decision per transition to avoid mixing subsequent exploratory decisions into the target.

**Architecture.** A shared 14→24→16 SiLU encoder processes each approach. Concatenate embeddings in green then red lane order with 18 context inputs, then use an 82→96→64 trunk with separate value and mean-centered advantage heads. Total 15,261 trainable parameters. Double DQN selects with online weights and evaluates with target weights. All four actions are legal at green age 30. Commit to 0, 5, 10 or 15 extra seconds then switch. Keep the existing clock, 3 s yellow, 30–60 s limits and unchanged J1/J2 ordering. No rule overrides.

## Verification

Frozen seed 11, pilot traces 160–162. Light, directional and surge runs took 1.672, 4.516 and 7.125 s respectively. The full readiness run took 42.36 s including startup and SUMO parity. All 2,742 vehicles finished without collision samples or teleports. Reconstructed reward, request counts, pending vehicles and queue means matched all 500 decisions. Greedy predictions agreed with the initial checkpoint. The audit bounded ETA counts by moving counts. Raw vehicle positions were not independently replayed.

The untrained seed chose zero extra seconds every time. A separate random-action check on trace 161 exercised the four actions 52, 35, 37 and 38 times, verified actual green and yellow intervals, replay dimensions and both terminals, and finished with zero optimizer updates. All 219 tests passed. A synthetic batch exercised optimization, target synchronization and deterministic continuation after checkpoint restore. No traffic transitions were used for training. The full parallel training path and learned performance remain unverified.

## Phase 48 proposal

Run fresh seeds 11, 23, 37, 53 and 71 for 30 episodes each. Match Phase 41 traces 1100–1129 and validation 2600–2611, SUMO seed trace + 10000, 1,500 s demand, no warm-up, drain to 6,000 s. All 42 route hashes and five B references verified. Validation is reused development data. The final split remains sealed.

Use 64 uniform replay updates per episode, batch 64, Adam 0.0005, target copy every 200 updates, 1,920 updates and nine copies per seed. Epsilon declines from 1 to 0.1 by episode 24, then stays there during training. Save initial and episode 10, 20 and 30 checkpoints. Freeze evaluation at episode 30 with zero exploration. Rerun B, fixed 30, fixed 42, actuated and Max Pressure. Total 318 simulations, five CPU workers, 25-minute wall guard checked between runs. This is a budget, not a measured campaign runtime.

Keep timeouts and report failures first. Compare delay on common complete traces, per-origin means and p95, completion, censored outstanding burden, queues, stopped time and safety. Pair by trace and model seed. Check action distributions and traffic sensitivity against initialization. This bundled redesign cannot identify the separate causal contribution of each change. Do not select a best seed or promote the agent from reward alone.

See the experiment history for commands.
