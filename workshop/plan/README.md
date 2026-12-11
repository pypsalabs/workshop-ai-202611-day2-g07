# Calibration plan, in macro steps

One macro step = one chat with the agent. Start each chat with:

> Read `AGENTS.md`, `workshop/BACKCAST.md` and `workshop/plan/<file>` and carry out that macro step.

Each step file is self-contained: goal, what is already there, tasks, outputs, done criteria.
When a step is finished, the chat updates the status table below, writes the step's `NOTES.md`
in its interchange folder (convention: `workshop/interchange/README.md`), commits and pushes
(`git pull --rebase` first).

| Step | File | Content | Status |
|---|---|---|---|
| M1 | [M1_diagnostics.md](M1_diagnostics.md) | Diagnostics: inputs, mix, curtailment by technology, prices, import/export vs observed | **done** 2026-12-11: `workshop/interchange/2026-12-11_diagnostics/diagnostics.py`, findings in its [REPORT.md](../interchange/2026-12-11_diagnostics/REPORT.md) |
| M2 | [M2_wind.md](M2_wind.md) | Wind availability `p_max_pu_cal = f(p_max_pu)`, onshore and offshore separately | **next**; data fetched, fit open |
| M3 | [M3_renewable_dispatch.md](M3_renewable_dispatch.md) | Renewables as must-take / negative bids in the market run (no flexible plant); expensive renewable curtailment in redispatch | open |
| M4 | [M4_availability_mustrun.md](M4_availability_mustrun.md) | Plant unavailability (announced outages, fallback availability factors); CHP must-run floors from heat demand (public temperature data) | open |
| M5 | [M5_borders.md](M5_borders.md) | Import capability (`s_max_pu` of cross-border lines) and export limit at high renewables | open |
| M6 | [M6_unit_commitment.md](M6_unit_commitment.md) | Unit commitment: MILP market run, its commitment as lower bound in the grid run; fallback linearized UC with start-up cost | open |
| M7 | [M7_handin.md](M7_handin.md) | Final scores, test-week predictions, hand-in | open |

The plan as a whole (task, approach, decisions, data, risks): [overall_plan.md](overall_plan.md).

Order: M1 first (every later step uses its plots to judge a change), then M2 → M3 → M4 → M5 → M6,
then M7. Inputs first (wind, availability), market rules next, unit commitment last because it is the
slowest and interacts with M3/M4 (all three create negative prices and must-run; judge each on its own
row in the score table, do not tune one to compensate another).
After each of M2 to M6: rerun `backcast_all`, rerun the M1 diagnostics
(`pixi run python workshop/interchange/2026-12-11_diagnostics/diagnostics.py`, then `report.py`), add one row to the score
table below. One change at a time, one commit per change.

## Score table (training weeks)

| After | Jan price MAE | Jun price MAE | Jan curt. MAE GWh/d | Jun curt. MAE GWh/d | Jun neg.-price h (obs 32) | Note |
|---|---|---|---|---|---|---|
| Baseline | 22.2 | 18.7 | 20.4 | 72.5 | 0 | `workshop/backcast-baseline/` |

## Rules that hold for every step

- Run: `pixi run snakemake backcast_all -c4 --configfile config/config.backcast.yaml` (target first).
- Scored quantities stay as defined in `scripts/backcast/compute_metrics.py`.
- **Never** fetch or open observed outcomes of 15 to 21 September 2025 (prices, flows, generation,
  curtailment, aggregates including those days). Fetch scripts carry a guard that refuses September.
  Data known before the auction (forecasts, capacities, outages, trade limits) is allowed for any week.
- Parameters come from sources or from physical reasoning, not from sweeping against the training
  scores. Where the group decides otherwise, the step's `NOTES.md` says so.
- Plots in the workshop style (`.claude/skills/plot-style/SKILL.md`, `workshop/plotstyle/`).
- Downloaded raw files go into a `raw/` folder (git-ignored); parse them with `python -I`.

## Facts established so far (2026-12-11)

- Workflow is current: dry run of `backcast_all` → nothing to do.
- pypsa 1.2.4, solver COPT (barrier + crossover, LP settings in `config/config.backcast.yaml`).
- DE thermal units: one per node and carrier (CCGT 96, OCGT 100, coal 29, lignite 17, oil 100,
  biomass 100); `p_min_pu`, start-up cost, minimum up time all 0; none committable.
  PyPSA-Eur's own UC parameters are in `data/unit_commitment.csv`.
- Cross-border branches of DE: 19 AC lines (AT 5, CH 2, CZ 2, DK 1, FR 2, LU 1, NL 4, PL 2) and
  2 DC links (BE, DK). No NO and SE (they exist in reality).
- Energy-Charts API (no token) sign convention for cross-border data: **positive = import into DE**
  (checked: 6 Jan 2025 12:00 UTC, DE exporting ~10 GW, both `/cbpf` and `/cbet` sum −10).
- Grid run has transmission losses (lines `p0 + p1 ≠ 0`, 0.6 to 0.8 GW inside DE); the market run has none
  inside the zone (copper links). Energy balances must include them.
- Baseline merit order puts hard coal (89 EUR/MWh) before lignite (112) and runs biomass flat at 9 GW;
  observed: lignite baseload, gas 1.3 TWh/week in January (M1 `NOTES.md`).
- **Group decision (2026-12-11):** no grid-caused solar curtailment in the model (TSO curtailment hits wind;
  solar is curtailed by DSOs, not in the observed series). Scored definition unchanged; see M3.
- Adaptations after M1 are in each step file under "Adaptations after M1". Decided: solar availability not adapted
  (M2). Open: order M3/M5 (recommendation M5 first, see M3), lignite minimum operation (options A-D in M4).
