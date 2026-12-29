# Traffic Lab · Double DQN and Max Pressure in SUMO

Can two traffic lights learn to reduce delay without making drivers on side roads wait longer? On this simulated corridor, **Max Pressure had the lowest mean delay in light and directional traffic. Fixed 42-second greens performed best during surges.** None of the three learned controllers met both objectives across all three demand patterns.

[Run the demo](#run-the-demo) · [Test results](#test-results) · [Reproduce the analysis](#reproduce-the-analysis) · [Research paper (PDF)](docs/Research-report.pdf)

![Directional delay split into waiting for entry and time lost after entry. Max Pressure averaged 450 seconds, compared with 642 for Agent B.](docs/figures/directional.png)

**Most of the difference was outside the network.** When an approach fills up, SUMO holds new vehicles at their origins. On the seven directional traces every controller finished, drivers waited **383 seconds** to enter under Agent B and **230 seconds** under Max Pressure. That accounts for 80% of the delay gap. A detector at the stop line misses this part of the queue.

## Run the demo

Download and extract the repository or open a local checkout. Run the PowerShell examples from the project root.

### Compare controllers in a browser

Open [demo/TrafficLab.html](demo/TrafficLab.html) locally. On GitHub, use **Download raw file** to save the HTML first. The replay works offline without Python, SUMO or model weights.

1. Choose **Directional** and compare **Agent B** with **Max Pressure**.
2. Press **Play** or drag the time slider. Watch how far the queue stretches between the junctions.
3. Switch to **Surge** and compare how quickly space opens on the connecting road.

The browser shows recorded SUMO positions for the first 1,500 seconds. The evaluation continues after demand stops, allowing up to 4,500 more seconds for traffic to clear.

### Replay a recorded signal plan in SUMO

With SUMO 1.22.0 on your path, choose one of these examples. In the GUI, press **Play** and adjust the delay slider. You can also open a configuration directly from [demo/SUMO](demo/SUMO/).

```powershell
sumo-gui -c demo/SUMO/directional-pressure.sumocfg
sumo-gui -c demo/SUMO/surge-B11.sumocfg
```

The 24 configurations cover eight controllers on three traces. Keep the network and route files beside the configurations. The signals follow recorded plans, so even the learned examples run without checkpoints. The directional pressure replay uses trace 3001 and finishes all 941 trips.

| Congestion that cleared | Gridlock at the same junction |
|:---:|:---:|
| ![J1 with queues behind the red signal and an open junction centre](docs/latex/sumo/queue.png) | ![Three vehicles occupying conflicting paths inside J1 during gridlock](docs/latex/sumo/close.png) |
| Trace 3002 at 1,001 s. The centre of J1 is open. All 1,444 trips eventually finished. | Trace 1408 at 2,001 s. Three vehicles blocked one another inside J1 despite repeated greens. |

The gridlock image comes from a [separate development experiment](docs/PHASE25.md). The same three vehicles remained stationary in every saved state from 1,650 to 6,000 seconds. Of 868 unfinished trips, 675 were still waiting to enter. The [paper](docs/Research-report.pdf) shows the full corridor and both close-ups on pages 24–26.

## Test results

The [evaluation protocol](docs/FINAL_PROTOCOL.md) specified Agent B versus Max Pressure as the primary comparison before testing. Each of 24 unseen traffic traces ran with five rule controllers and three learned designs trained under five seeds each. **479 of 480 simulations finished** by 6,000 seconds. SUMO recorded no collisions or teleports.

Mean delay is the time between scheduled and actual entry **plus** SUMO time loss after entry, in seconds per scheduled vehicle. Lower is better. Each trace and training seed receives equal weight.

| Controller | Light | Directional | Surge | Failed runs |
|:---|---:|---:|---:|---:|
| Max Pressure | **29.54** | **449.95** | 1,071.79 | 0/24 |
| Pressure with matched actions | 29.96 | 534.38 | 1,054.79 | 0/24 |
| Actuated | 34.49 | 601.93 | 1,098.36 | 0/24 |
| Fixed 30 s | 30.24 | 687.57 | 1,040.05 | 0/24 |
| Fixed 42 s | 36.05 | 739.46 | **1,019.22** | 0/24 |
| Agent B · duration-normalized reward | 35.56 | 641.59 | 1,043.53 | 0/120 |
| Double DQN with approach encoder | 36.28 | 748.50 | 1,090.48 | 0/120 |
| Pressure-guided Double DQN | 36.07 | 745.26 | 1,065.40 | 1/120 |

Hybrid seed 37 left 579 vehicles unfinished on trace 3001, including 393 waiting to enter. The delay table uses only traces finished by every controller and seed, leaving seven directional traces and eight each for light traffic and surges. [Failure counts and capped journey times](results/phase50/summary.csv) include all runs.

### Did Max Pressure win because it could decide more often?

Both junctions enforce 30–60 seconds of green and three seconds of yellow. After 30 seconds, Max Pressure can reconsider every second. The agents choose one extension of 0, 5, 10 or 15 seconds before switching.

Giving pressure control those same four choices narrowed its directional advantage over Agent B from **191.64 to 107.21 seconds** per vehicle. The change also affects how pressure maps to a duration, so the comparison cannot isolate timing alone. The original gap had a paired 95% interval of 134.89 to 253.02 seconds.

### Did learning help during surges?

![Eight surge traces. Agent B and Max Pressure each had lower average delay on four. Trace 3014 accounts for most of B's overall advantage.](docs/figures/surge.png)

Each circle is one trained Agent B compared with Max Pressure on identical demand. Diamonds mark the five-seed means. Agent B saved **28.26 seconds** on average, but the paired 95% interval ranged from a 96.81-second saving to a 30.31-second loss. Omitting trace 3014 reduces the estimated saving to 4.13 seconds. The reported result keeps all eight traces.

### What happened on the side roads?

On directional traffic from the south approach to J1 (`-E3`), Agent B reduced mean delay by 1.3 seconds while the 95th percentile rose by 10.5 seconds. The protocol flagged an increase in either measure. The [per-origin comparisons](results/phase50/paired.csv) follow trips from entry to exit, so they cannot assign the loss to a particular signal. The study covers one synthetic network.

## Reproduce the analysis

The Python examples use Windows PowerShell, Python 3.12.16, CPU PyTorch 2.9.1 and NumPy 2.3.5. Check that `python` resolves to Python 3.12 before creating the environment. The analysis reads the committed CSVs and needs no model weights.

```powershell
python --version
python -m venv .venv
$python = ".\.venv\Scripts\python.exe"
& $python -m pip install -r requirements-phase4.txt
New-Item -ItemType Directory -Force runs | Out-Null
& $python -m research.phase50.report results/phase50
```

The command verifies the input hashes and prints a fresh `runs/report50-*` directory. Compare its `summary.csv`, `paired.csv`, `matched.csv` and `seeds.csv` with the [archived tables](results/phase50/README.md). The 95% intervals use 5,000 paired bootstrap draws over traces and training seeds.

### Run a live controller

Install SUMO 1.22.0 with its matching TraCI tools. Put `sumo.exe` on your path or set `SUMO_HOME` to the installation directory. Use the same PowerShell session for the following command.

```powershell
& $python -m research.phase50.live --controller pressure --traffic directional --headless
```

This computes decisions on separate pilot demand. In the Windows verification run, 943 trips finished with 466.005 seconds of mean delay. Remove `--headless` to watch it in SUMO GUI. The printed folder contains the run manifest and trip records.

- **Traffic options** include `light`, `directional`, `surge`.
- **Live rules** include `pressure`, `graded` (matched pressure), `actuated`, `fixed30`, `scripted` (fixed 42).
- **Live learned policies** `B`, `new` and `hybrid` require the original checkpoint archives referenced by [final.py](research/phase50/final.py). These archives are excluded from the repository. Use a recorded replay to inspect learned behavior without weights.

### Tests and figure generation

```powershell
& $python -m unittest discover -s tests
```

One test skips when the original project archive is absent. To regenerate the two README charts, install Matplotlib separately and run [plot.py](docs/figures/plot.py) with that interpreter. It reads [runs.csv](results/phase50/runs.csv). The research pipeline does not require Matplotlib.

<details>
<summary>Rebuild the research paper or repeat the archived evaluation</summary>

For the PDF, copy [Research-report.tex](docs/latex/Research-report.tex) and the [sumo](docs/latex/sumo/) directory into the same build folder. Run `pdflatex Research-report.tex` twice there with TikZ and Latin Modern installed.

Repeating the full simulation requires the local archives for all 15 trained models. With those available, run `& $python -m research.phase50.final --final`. Pass the printed run directory to `research.phase50.audit` and `research.phase50.demo`. The report command takes the audited directory. The viewer command takes the original run directory followed by the demo output directory. Each module runs with `& $python -m` and writes a new output folder.

</details>

## Code and evidence

| Question | Files |
|---|---|
| How are signal changes constrained and trips scored? | [Signal rules](research/signals.py) · [Evaluator](research/evaluate.py) |
| How did the agents change? | [Double DQN](research/phase40/agent.py) · [Agent B reward](research/phase41/pilot.py) · [Approach encoder](research/phase47/agent.py) · [Hybrid](research/phase49/agent.py) |
| What failed during development? | [Original audit](docs/AUDIT.md) · [Experiment history](RESEARCH_LOG.md) |
| How were results audited and replayed? | [Evaluation code](research/phase50/) · [Data guide](results/phase50/README.md) · [LaTeX source](docs/latex/) |

Test traces 3000–3023 have already been evaluated. Future tuning requires a fresh test set for an independent comparison.
