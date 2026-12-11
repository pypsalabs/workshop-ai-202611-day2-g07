# Calibration plan, in macro steps

One macro step = one chat with the agent. Start each chat with:

> Read `AGENTS.md`, `workshop/BACKCAST.md` and `workshop/plan/<file>` and carry out that macro step.

Each step file is self-contained: goal, what is already there, tasks, outputs, done criteria.
When a step is finished, the chat updates the status table below, writes the step's `NOTES.md`
in its interchange folder (convention: `workshop/interchange/README.md`), commits and pushes
(`git pull --rebase` first).

| Step | File | Content | Status |
|---|---|---|---|
| M1 | [M1_diagnostics.md](M1_diagnostics.md) | Diagnostics: inputs, mix, curtailment by technology, prices, import/export vs observed | data fetched, script open |
| M2 | [M2_wind.md](M2_wind.md) | Wind availability `p_max_pu_cal = f(p_max_pu)`, onshore and offshore separately | data fetched, fit open |
| M3 | [M3_borders.md](M3_borders.md) | Import capability (`s_max_pu` of cross-border lines) and export limit at high renewables | open |
| M4 | [M4_unit_commitment.md](M4_unit_commitment.md) | Unit commitment (MILP) in the market run, its commitment as lower bound in the grid run | open |
| M5 | [M5_handin.md](M5_handin.md) | Final scores, test-week predictions, hand-in | open |

Order: M1 first (every later step uses its plots to judge a change), then M2 → M3 → M4, then M5.
After each of M2 to M4: rerun `backcast_all`, rerun the M1 diagnostics, add one row to the score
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
