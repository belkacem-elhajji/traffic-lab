# Traffic RL v2 | Legacy audit and first experiment

22 December 2026 · Traffic Lab · SUMO simulation only

**Research question.** Under identical vehicle arrivals and signal clearance rules, does a learned policy reduce journey delay compared with fixed-time and traffic-responsive controllers, without starving a movement?

**Decision.** Rebuild the comparison before tuning the policy. There are several independent explanations for the old reward advantage. The surviving evidence cannot establish which one caused the result.

## What the original project reported

The academic report describes two greedy agents, 100 evaluation episodes per controller and ten-episode moving averages. These are approximate readings from its results discussion, not recomputed estimates. No raw paired episode table was identified in the project trees.

| Network snapshot metric | Learned | Fixed program |
| --- | ---: | ---: |
| Current waiting time across active vehicles | 7.5–8 s | about 3.2 s |
| Mean speed | about 5 m/s | 7.4–7.6 m/s |
| Vehicles present | 24–26 | about 15.5 |
| Fraction waiting | about 45% | about 24% |
| Current wait among waiting vehicles | about 15 s late in evaluation | about 10.3 s late in evaluation |

The report says reward favored the agents. It also suggests the controller left more vehicles waiting. Road population depends on both arrivals and service. A higher return in one intersection does not establish a better policy there.

## New fixed-time diagnostic

Two fresh SUMO 1.22.0 runs, seed 42, had identical summaries and identical attribute values for every trip ID. This is a repeatability check on one surviving route, not a reconstruction of the paper's 100 episodes or evidence against a trained policy.

| Measure | Observed |
| --- | ---: |
| Vehicles scheduled / finished at 1,500 s | 322 / 303 |
| Finished after allowing the network to drain | 322 at simulation time 1,599 s |
| Mean delay including insertion | 32.08 s |
| 95th percentile delay, nearest rank | 74.85 s |
| Mean accumulated stopped time per trip | 18.94 s |
| Detector vehicle samples / distinct detector–vehicle pairs by 1,500 s | 6,322 / 502 |
| Collision vehicle samples / teleport starts | 0 / 0 |

**Interpretation.** The 19 trips still unfinished at the old cutoff matter. Some vehicles departed close to the cutoff. The legacy 3.2 s snapshot is a different quantity from 18.94 s accumulated over whole trips. Do not compare those numbers directly. Across the eight detectors a given detector–vehicle pair appeared 12.6 times on average. Neither the 6,322 samples nor the 502 distinct pairs measures completed trips. This confirms repeat counting in the underlying signal. It does not show how a trained agent responded to it.

The fixture uses the saved multi/sumo2 episode 1 routes, whose generation comment is dated 6 September 2025. Demand was already determined. Seed 42 controls SUMO, not generation of that file. The native static signal program is 42 s green, 3 s yellow, 42 s opposing green, 3 s yellow at J1 and J2. One-second simulation steps, teleport timeout disabled, no controller overrides, 600 s maximum drain. Summary values come from tripinfo. The input copies omit generation comments containing old absolute paths. See results/fixed-42.json for exact hashes and results/fixed-42-trips.csv for trip records.

## Which implementation is which

Source references below use the original line numbers. Read legacy/<variant>/<filename>.txt in this workspace. The 116-entry local manifest records original paths relative to the user profile, sizes and SHA-256 digests.

- **submission** — the French academic delivery with the report. Train.py lines 22–42 configure 1,500 episodes of up to 1,500 steps, replay capacity 100,000 per agent, batch 256, one update opportunity every four steps and exploration decay over 1,400 episodes. Training and evaluation reference the separate multi/sumo2 directory. The submitted network and detector XML match sumo2 byte for byte. This version best matches the report's evaluation count. Its exact connection to the recorded results is unproven.
- **multi** — Traffic_lights_multi_agents contains several experiments. Train.py selects sumo3 for 500 episodes, while Evaluate.py selects sumo2 for 500 and BaseLine.py selects sumo2 for 100. The detector XML differs between sumo2 and sumo3. Do not mix observation schemas or assume the newest file produced the plots.
- **single** — traffic_light_rl has a different network, a 2,000-episode training configuration, separate evaluation code, plots and a model.pth. Base.py and evaluation.py use the same starting seed formula. The specific seed mismatch below concerns the submitted multi-agent comparison.
- A fourth project root contains a PyCharm starter script. Eight distinct final agent weight files form four candidate pairs under Desktop/models. A filename does not establish training identity. No weights or historical Python files were executed.

## Findings in priority order

1. **Traffic was not paired by design.** Evaluate.py 45 uses 1000 + episode. BaseLine.py 42 uses 42 + episode for 20 runs and then random draws. Train.py 59 uses that same early sequence. The scripts regenerate demand, rewrite a shared SUMO config and remove temporary routes. One failed route can silently remove a comparison. Freeze routes once per scenario and give each policy identical bytes. Log scheduled IDs and failures.
2. **The two actions do not mean what the learner expects.** In environnement.py 421–426 and 472–497 action 0 lets the static program progress. Action 1 can jump from phase 0 to 2 or 2 to 0, bypassing yellow. The 30-step counter tracks requested changes that were applied, not every automatic transition. Train.py 200–208 records the requested action even when ignored. Log requests, allowed actions and actual phase transitions separately. Enforce clearance before benchmarking learned control.
3. **The reward can credit a standing queue.** environnement.py 356–360, 389–394 and 542–551 counts detector presence repeatedly. Five stationary cars sampled for ten nonempty steps give the full +0.4 throughput term without a crossing. Empty approaches do not append detector counts, so the window can also retain stale values. The fairness factor is scaled by 0.05 twice, giving at most +0.0025. The multi variant at 417–426 and 675–676 still counts presence and its normalized flow term plateaus at 1/1.2 for counts above 8.33. Test vehicle crossings and queue cost separately.
4. **Several metrics duplicate one another.** Evaluate.py 178–198 and BaseLine.py 118–137 compute both mean waiting time and sum divided by count from the same vector. Both sample every ten steps, then average snapshots. The reward uses a different detector-limited population and a rolling slice of individual observations. Log trip outcomes independently, including tail delay, completion and per-approach service.
5. **The submitted DQN already has Double DQN targets.** Agent.py 76–102 selects actions with the online network and evaluates with the target network. It soft-updates after optimization and Train.py 221–223 also hard-copies every 1,000 steps. The tensor in environnement.py 194 and 311–327 has three unused padded positions for a nonempty detector list. The state lacks elapsed green and an action mask. Audit these choices independently.
6. **Endpoint handling can bias results.** environnement.py 444–448 stops a congested run when its recent wait statistic exceeds 120 s. Train.py 201–207 folds time truncation into terminal flags. Agent.py 81 then drops bootstrapping in either case. Preserve the old behavior only in a labeled reproduction. For the new task specify the horizon, truncation policy and failure accounting before training.

## Experiment order

1. Bind each candidate checkpoint to detector order, dimensions, agent IDs and geometry where possible. If identity cannot be established, label the run a reconstruction. Never select weights on the final test set.
2. Build the phase-transition controller and deterministic paired demand suite. Include uncongested, directional peak and oversaturated cases. Compare native fixed timing with actuated and max-pressure control before training. Record action and phase traces.
3. Start with one repeatable Double DQN implementation. Compare the legacy reward, queue cost and measured discharge under the same phase constraints. Ablate timing observations and target updates separately. Then test independent versus coordinated learning, PPO or MAPPO if the experiments justify that cost.
4. Freeze training, validation and test splits. Start with a five-training-seed pilot and size the held-out study from observed variance and compute budget. Report paired per-scenario differences, interval estimates clustered by training seed and demand, and failure counts. Keep individual vehicles and simulation steps out of the independent replicate count. Report negative results and resource costs.

**Open questions.** Which pair produced the report? Can the historical routes or episode logs be recovered? How much does demand imbalance explain? No new learned-policy ranking is claimed.
