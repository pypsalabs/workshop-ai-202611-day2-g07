# Calibration plan, in macro steps

One macro step = one chat with the agent. Start each chat with:

> Read `AGENTS.md`, `workshop/BACKCAST.md` and `workshop/plan/<file>` and carry out that macro step.

Each step file is self-contained: goal, what is already there, tasks, outputs, done criteria.
When a step is finished, the chat updates the status table below, writes the step's `NOTES.md`
in its interchange folder (convention: `workshop/interchange/README.md`), commits and pushes
(`git pull --rebase` first).

Steps in the order they are carried out (file names keep their original numbers):

| Order | Step | File | Content | Status |
|---|---|---|---|---|
| 0 | M1 | [M1_diagnostics.md](M1_diagnostics.md) | Diagnostics: inputs, mix, curtailment by technology, prices, borders, price response vs observed | **done** 2026-12-11: [REPORT.md](../interchange/2026-12-11_diagnostics/REPORT.md) |
| 1 | M2 | [M2_wind.md](M2_wind.md) | Offshore capacity to the right sea, then wind availability `f(p_max_pu)` onshore and offshore | **done** 2026-12-11: [NOTES.md](../interchange/2026-12-11_wind-calibration/NOTES.md); open options for the group there |
| 1b | M2c | [M2c_wind_timeseries.md](M2c_wind_timeseries.md) | Wind availability from the weather time series (wind speed, physical loss chain first, free curve as alternative), options S0–S7 tested in sequence by hourly leave-one-month-out, with subagents; replaces A0.2 or follows A0 (group decision) | **proposed** |
| 2 | M4.1 | [M4_1_costs.md](M4_1_costs.md) | Running costs: published 2025 fuel and CO2 prices, cost spread within a node (part 4c of M4) | **next, ready to start** (after the M2 follow-up is committed) |
| 2b | M3b | [M3b_solar_redispatch.md](M3b_solar_redispatch.md) | No grid-caused solar curtailment (grid run only; part of M3, independent of M4/M5) | **ready**; before or after M4.1, one change at a time |
| 2c | M4 rest | [M4_availability_mustrun.md](M4_availability_mustrun.md) | Availability (incl. biomass), CHP must-run from heat demand, transitional lignite floor | open; needs D4 |
| 3 | M5 | [M5_borders.md](M5_borders.md) | Seasonal published NTC per border as `s_max_pu` (**market run only**, since C2); export limit at high renewables | open; needs D5 |
| 3b | M5b | [M5b_flowbased.md](M5b_flowbased.md) | Flow-based market coupling: third model with zonal PTDF from the nodal PTDF and GSK from the market results; RAM, minRAM, CNEC; compare with the NTC market on validation weeks, then adopt by group decision | idea, planned (changes the shared workflow) |
| 4 | M3 rest | [M3_renewable_dispatch.md](M3_renewable_dispatch.md) | Renewables as must-take / negative bids (3a); wind redispatch cost (3b) | open; needs D3 |
| 5 | M6 | [M6_unit_commitment.md](M6_unit_commitment.md) | Unit commitment (replaces the transitional lignite floor) | open |
| 6 | M7 | [M7_handin.md](M7_handin.md) | Final scores, test-week predictions, hand-in | open |
| ∥ | D | [D_sources_M4_M5_M3.md](D_sources_M4_M5_M3.md) | Collect published inputs: heat demand/CHP/plant parameters (D4), seasonal NTC (D5), renewable marketing (D3); no model change | **ready, can run in parallel now** (second group member, own workspace) |
| ⚙ | **AUTO** | [D_auftrag_autonom.md](D_auftrag_autonom.md) | **Makro-Schritt AUTO, autonom, Ziel ≈ 90 min:** M2-Reparatur nach M2c (+ Zeitreihen-Merkmale), Daten D1–D8, M3b, M4.1, M5 (NTC), Rest von M4, M3a/3b; Subagenten in `.claude/agents/`; Annahmen-Register; Validierungswochen. Startprompt am Ende der Datei | **ready to start** |

The plan as a whole (task, approach, decisions, data, risks): [overall_plan.md](overall_plan.md).

Order since 2026-12-11 (after M2.3): **AUTO** covers M2c, M4.1, M3b, M4 rest, M5 (NTC) and M3 rest in one autonomous run (see `D_auftrag_autonom.md`); then M5b (flow-based), M6, M7, and option C of M2 (January rechecked). The single steps below remain the reference for each part. Earlier order (adapted after M1; split after M2): M1 → M2 → M4.1 → M3b → M4 rest → M5 → M3 rest → M6 → M7, with D in parallel. M3b may also come before M4.1. Inputs first (wind; plant
costs, availability and must-run), then the borders (published NTC is an input, and with today's
borders neighbours absorb any surplus at ~0 EUR/MWh, which would hide the effect of M3), then the
renewable bidding rules, unit commitment last because it is the slowest and interacts with M3/M4 (all
three create negative prices and must-run; judge each on its own row in the score table, do not tune one
to compensate another).
After each of M2 to M6: rerun `backcast_all`, rerun the M1 diagnostics
(`pixi run python workshop/interchange/2026-12-11_diagnostics/diagnostics.py`, then `report.py`), add one row to the score
table below. One change at a time, one commit per change.

## Score table (training weeks)

| After | Jan price MAE | Jun price MAE | Jan curt. MAE GWh/d | Jun curt. MAE GWh/d | Jun neg.-price h (obs 32) | Val. price MAE (3 wks after G1, daily; 4 wks before) | Note |
|---|---|---|---|---|---|---|---|
| Baseline | 22.2 | 18.7 | 20.4 | 72.5 | 0 | – | `workshop/backcast-baseline/` |
| M2.1 offshore to published sea split | 22.2 | 18.7 | 23.0 | 60.7 | 0 | – | offshore grid curtailment Jan 102→49, Jun 277→167 GWh |
| M2.2 wind curves f(p_max_pu) to TSO forecast | 25.9 | 19.6 | 44.9 | 29.7 | 0 | – | wind ≈ forecast; Jan curtailment 8 vs 322 GWh (no must-run yet, M4); Jan price bias +8.5 |
| M2.3 curves fitted on 2025 without Sep, offshore winter/summer | 25.6 | 19.6 | 43.8 | 29.8 | 0 | – | out-of-sample monthly error onshore 10.9→4.5 %, offshore 15.4→7.7 %; Jan curtailment 16 vs 322 GWh |
| AUTO start (= M2.3), validation weeks solved | 25.6 | 19.6 | 43.8 | 29.8 | 0 | 21.8 | `autonomous-run/val/00_start`; val. neg.-price h model 0 vs obs 59 |
| B1 M3b: no grid-caused solar curtailment (grid run, solar −1000 EUR/MWh) | 25.6 | 19.6 | 44.1 | 23.1 | 0 | – | grid solar curtailment Jun 175→0 GWh, wind 207→309 GWh; load shedding unchanged (605 MWh Jan) |
| C1: no line losses in the backcast solves (`transmission_losses: 0`) | 25.8 | 19.6 | 43.4 | 26.8 | 0 | – | load already contains losses, market run has none inside DE; Jun curtailment 390 GWh (obs 230) |
| C2: grid run = redispatch of the market run; B1 moved into it (solar +1000, wind/ror/biomass +300 EUR/MWh extra curtailment cost) | 25.8 | 19.6 | 13.7 | 67.6 | 0 | – | Jan 227 vs 322 GWh (corr. 0.91); Jun 701 vs 230 GWh, solar 0; countertrade Jan 0.3, **Jun 1.4 TWh**: market run loads all border lines at once, needs M5 trade limits (market run only, see M5_borders.md) |
| B2 M4.1: running costs from 2025 fuel/CO2 prices of the month before the week | 25.1 | 20.4 | 42.6 | 23.0 | 0 | – | *scores measured on the B1 state, before C1/C2 were merged;* lignite now below coal (Jan, mean over all countries' generators: 90 vs 103 EUR/MWh); June CCGT 118→101; price bias Jan +7.2, Jun −1.1 |
| B2a waste incineration must-run (group decision G2) | 24.6 | 20.9 | 40.7 | 21.4 | 0 | – | *measured before C1/C2;* price bias Jan +5.8, Jun −4.7; load shedding unchanged; validation now 3 weeks (G1), start state 19.7 |
| Start on C1/C2 (M2.3 wind + C1 + C2, no B2/B2a), validation weeks solved | 25.8 | 19.6 | 15.0 | 66.9 | 0 | 19.5 | re-solve of C2 state (C2 row: 13.7/67.6, solver spread); `autonomous-run/val/01_start_C1C2` |
| B2 on C1/C2: running costs from 2025 fuel/CO2 prices of the month before the week | 25.2 | 20.5 | 19.1 | 66.4 | 0 | – | price bias Jan +9.1, Jun −1.1; countertrade Jan 0.48, Jun 1.38 TWh (incl. lead-in days); load shedding unchanged (605 MWh Jan, abroad) |
| B4 M5: published NTC as net-exchange limit per direction, CH (1146 out / 3867 in) and DK (3500), market run only | 25.2 | 19.0 | 22.4 | 49.9 | 0 | – | `autonomous-run/B4_ntc/`; Jun curtailment 693→577 GWh, countertrade Jun 1.38→0.87 TWh, Jan 0.48; price bias Jan +9.1, Jun −2.7; Jan market run CH flips from 111 GWh export to 227 GWh import (obs. 86 export): DE→CH limit binds, check direction (A127) |
| B4 (M5): published NTC per direction as net-exchange limit, market run only (CH 1146/3867, DK 3500 MW; other borders 0.7) | 25.2 | 19.0 | 22.4 | 49.9 | 0 | – | countertrade Jun 1.38→0.87 TWh, Jan 0.48 unchanged (limits bind: CH 158 h, DK 76 h; price unchanged); Jun curtailment 693→577 GWh (obs 230) |
| B2a on B4: waste incineration must-run, all countries (G2) | 24.3 | 19.8 | 17.9 | 56.2 | 0 | – | price bias Jan +7.7, Jun −7.3; waste at p_max_pu 1.0 = 3.1 GW constant in DE (review: likely too high, utilisation factor open); countertrade Jun 0.94 TWh |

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
- Thermal plants: `p_min_pu` 0 for every carrier, no start-up cost, no min up/down time, no ramp limits,
  none committable (also nuclear abroad). Each node merges its plants of one carrier into one block.
  Mean marginal cost lignite 112 > coal 89 EUR/MWh, so coal runs first; cause: cost data (CO2 intensity
  0.407 vs 0.336 t/MWh_th, fuel 7.94 vs 7.82 EUR/MWh_th), not efficiencies (plant-specific for 99 % of
  lignite capacity; corrected 2026-12-11).
- Observed (M1 report, section 6): thermal output rises gradually with price and never reaches zero; at
  prices ≤ 0 in June ~9 GW thermal still ran (lignite 2.9, hard coal 1.1, gas 1.2, biomass+waste 4.2 GW).
  Context only, not a fit target.
- Offshore: model 4.9 GW at Baltic nodes, published 1.8 GW (WindGuard, 31.12.2024: North Sea 7,391 MW,
  Baltic 1,831 MW). Moving capacity alone lowers available offshore energy by only 2–3 %.

## Group decisions after M1 (2026-12-11)

- No grid-caused solar curtailment in the model (TSO curtailment hits wind; solar is curtailed by DSOs and
  not in the observed series). Scored definition unchanged; implemented in M3.
- Solar availability is not adapted (M2).
- Do not match cross-border flows; seasonal published NTC per border as `s_max_pu` (M5).
- Order M5 before M3; lignite: running costs first (M4 4c), then a transitional floor from literature,
  replaced by unit commitment in M6. (Adopted with the instruction to adapt the whole plan; revisit if
  the group disagrees.)
- Every step: rerun `diagnostics.py` and `report.py` and compare with the M1 report. Both take an
  output folder (`diagnostics.py <dir>`, `report.py <dir>`); write into the step's interchange folder so
  the M1 baseline report stays.

## Group decisions in M2 (2026-12-11)

- Wind target: TSO day-ahead forecast, fitted curve per technology (not hourly scaling to the forecast).
- After M2 January grid curtailment is 8 vs 322 GWh observed: the baseline's curtailment came from wind
  that did not exist. Expected to come back with must-run (M4) and borders (M5); do not raise the wind to
  recover it. Open options (lower bound from measured output; offshore turbine/smoothing in the workflow)
  in the M2 NOTES.md.
- Follow-up options A–D (`workshop/interchange/2026-12-11_wind-calibration/OPTIONS.md`): **D done**
  (M2.3: fit sample 2025 without September instead of the two training weeks, decision D2 changed), then
  C (recheck January after M4/M5), B only if needed, A not taken.
- Fit settings in `workshop/wind_fit.yaml` (mode robust / balanced / resolution, seasonal per
  technology); chosen by leave-one-month-out error: balanced, offshore winter/summer.
- `workshop/wind_calibration.csv` is a Snakemake input of the solves (`backcast: calibration_data`).
  Any data file `calibrate()` reads must be listed there, or a change will not rerun the solves.
