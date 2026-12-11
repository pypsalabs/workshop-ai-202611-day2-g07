# Calibration plan: backcast of Germany 2025

Status: 2026-12-11. The working instructions per step are in the step files `M1_…` to `M7_…`; the
status and score tables are in [README.md](README.md). This document explains the plan as a whole:
the task, the approach, the decisions taken and the data used. The first draft of this plan is in the
git history of this file (commit `b7d0fc7`).

## 0. Changes after M1 (2026-12-11)

The M1 report (`workshop/interchange/2026-12-11_diagnostics/REPORT.md`) changed the plan; the step files
and README carry the details and take precedence over the sections below.

- **Order:** M1 → M2 → M4 → M5 → M3 → M6 → M7 (borders before renewable bidding).
- **M2:** offshore capacity first moved to the published sea split (Baltic 1.8, not 4.9 GW), then the
  wind curves. Solar availability not adapted.
- **M4:** new first sub-step 4c on plant costs (2025 fuel/CO2 prices,
  cost spread within a node); must-run for every CHP carrier; biomass availability; transitional lignite
  floor (4d) until M6.
- **M3:** no grid-caused solar curtailment (TSO curtailment hits wind).
- **M5:** seasonal published NTC per border as `s_max_pu`; flows are not matched.
- **M5b (new):** flow-based market coupling as a third model: zonal PTDF = nodal PTDF × GSK from the
  market results, RAM with minRAM on critical elements; compared with the NTC market on validation
  weeks, adopted only by group decision.
- **M6:** replaces the lignite floor; commits per efficiency class if M4 split the generators.

## 0b. The autonomous macro step AUTO (2026-12-11)

After M2.3 the group bundled the decided steps into one autonomous run, `D_auftrag_autonom.md`
(start prompt at its end), with a soft target of about 90 minutes:

| Strand | Content | Who |
|---|---|---|
| D – data | weather extract (D1), fleet data (D2), fuel/CO2 prices, heat index, plant parameters, seasonal NTC, renewable marketing, validation prices (D3–D8); downloads restricted | `daten-recherche` subagents, parallel |
| W – wind | M2c: wind availability from the weather time series, options S0–S8 in fixed order, out-of-sample rule, offline | `methode`, `option-bewertung` subagents |
| M – model | B1 M3b, B2/B3 M4.1, B4 M5 (NTC), B5–B7 rest of M4, B8/B9 M3; then adoption of the M2c result | orchestrator |
| Close | assumption register, NOTES, German report | `dokumentation` subagent |

Principles: no questions (pre-decided rules, a decision subagent where a rule is indeterminate); method
sheets pushed before results; options decided by out-of-sample error (wind) or four validation weeks
(10 Mar, 12 May, 18 Aug, 20 Oct 2025), never by training scores or curtailment; every assumption in one
register; independent review before every push; autonomous commits and pushes per finished unit.
The subagents are defined in `.claude/agents/` (checked in with `git add -f`, since `.claude/` is
git-ignored). Not in AUTO: M5b (flow-based, changes the shared workflow), M6, M7.

## 1. Task

Calibrate the PyPSA-Eur model of the German power system of 2025 (100 German nodes, nine neighbours)
so that it reproduces two observed quantities:

- the **day-ahead price** of DE-LU, per hour (score: mean absolute error, EUR/MWh);
- the **wind and solar curtailment ordered by the TSOs**, per day (score: mean absolute error, GWh/day).

Tuning weeks: 6–12 January and 23–29 June 2025. Test week: 15–21 September 2025, scored by the
organisers only. Every change must therefore hold for any week of 2025.

Baseline: price MAE 22.2 (Jan) / 18.7 (Jun); curtailment MAE 20.4 / 72.5 GWh/day. The model price is
too flat, never negative (June: 32 negative hours observed), and June curtailment is 3× too high in
solar-shaped peaks.

## 2. How a week is modelled

Each week is solved twice (rule `solve_week`, `scripts/backcast/solve_week.py`), each time after the
group's `calibrate(n, variant, config)` in `workshop/calibration.py`:

| Run | Network | Used for |
|---|---|---|
| `market` | DE + LU one price zone (internal lines replaced by unlimited links), borders limited | the price |
| `grid` | every line limit | the curtailment |

Curtailment = (available − used wind and solar in DE in the grid run) − (the same in the market run),
per hour, not below zero: what the grid causes beyond what the market sheds itself. Both definitions
stay as in `scripts/backcast/compute_metrics.py`.

## 3. Approach

1. **See before changing (M1).** One diagnostics script compares, per training week, the inputs, the
   generation mix of both runs, curtailment split into onshore, offshore and solar, the prices, and
   the import/export per neighbour with observed data.
2. **Fix the inputs first (M2, M4).** Wind availability, then plant availability and heat-dependent
   must-run: known errors in what the model is given.
3. **Then the market rules (M3, M5).** How renewables bid and are curtailed, and how much can be traded
   across the borders.
4. **Unit commitment last (M6).** The slowest and most complex change, and it interacts with M3 and M4.
5. **Hand in (M7).**

One change at a time; after each change: rerun both weeks, rerun the diagnostics, add one row to the
score table, commit. A change is judged by whether it makes the model more realistic (diagnostics),
not only by a lower score.

## 4. The steps

### M1 – Diagnostics
Script `workshop/interchange/2026-12-11_diagnostics/diagnostics.py`. Figures per week: inputs (load,
available wind/solar, residual load), generation mix (market, grid, observed), curtailment by
technology vs observed daily total, prices with duration curve, net import per neighbour (market run
vs scheduled commercial exchanges, grid run vs physical flows). No model change.

### M2 – Wind availability
Model wind is too high: offshore about 2× the measured output, onshore 25 % too high in the windy
January week and far too peaky (peak 64 GW model vs 47 GW measured).
Calibration in `calibrate()`, separately for onshore and offshore, applied to every German wind
generator: `p_max_pu_cal = f(p_max_pu)`, `f` monotone piecewise linear (~5 knots), fitted so that the
German total matches the target over the two training weeks.

### M3 – Renewable bidding and the cost of curtailing renewables
- Market run: renewables are not a flexible plant. A must-take share cannot be curtailed by the market;
  the direct-marketing share bids at minus its market premium; a last-resort sink at −500 EUR/MWh keeps
  every hour solvable. This lets the price go negative when the surplus is real.
- Grid run: TSOs curtail renewables last (imputed price with a minimum factor of 10 under Redispatch
  2.0), so curtailing them carries an extra cost. Fallback: model the grid run as redispatch relative
  to the market dispatch.

### M4 – Plant availability and must-run
- Unavailable plants: announced unavailability (published before the auction, allowed for every week);
  fallback: seasonal availability factors per technology from the literature.
- CHP must-run floors that follow the heat demand: heat demand approximated from **public temperature
  data** (DWD hourly station data of large cities, population-weighted; alternative Open-Meteo;
  fallback the model's weather cutout), heating degree hours below 15 °C, smoothed over previous days,
  daily shape from the BDEW profile in `data/`.

### M5 – Borders
- Import capability: lower `s_max_pu` on cross-border lines (< 0.7).
- Export limit that falls when German renewable infeed is high, as a constraint on the net position.
  Preferred source: maximum net positions of flow-based market coupling (JAO, published before the
  auction); fallback: a rule based on the model's own renewable share with parameters from published
  transfer capacities.

### M6 – Unit commitment
- Market run: MILP unit commitment of large thermal units (lignite, coal, CCGT, nuclear) with
  parameters from `data/unit_commitment.csv` (minimum load, start-up cost, minimum up and down times);
  then commitment fixed and the LP re-solved to obtain prices.
- Grid run: MILP as well, with the **market commitment as lower bound**: units the market committed stay
  on, the grid run may start more (as redispatch can).
- Fallback 1: linearized unit commitment with start-up cost (LP, prices directly, ~25 s per solve).
  Fallback 2: no unit commitment, only the M4 must-run floors.
- Requires changes to the shared workflow (`solve_week.py`, `rules/backcast.smk`) and a config switch
  `backcast: unit_commitment: milp | linearized | none`.

### M7 – Hand-in
Final scores, review of every change for overfitting, test-week run (`backcast_test`), submission
`workshop/submission/2025-09-15.csv`, committed with the group's names.

## 5. Decisions taken by the group

| Topic | Decision | Recorded in |
|---|---|---|
| Diagnostics | standalone script, scoring rule untouched | M1 |
| Cross-border data | both commercial exchanges and physical flows | M1 |
| Wind fit | one curve per technology, `f(p_max_pu)`, fitted on the two whole training weeks | M2 |
| Wind target | availability before curtailment, without an ENTSO-E key: TSO day-ahead forecast (recommended) or measured output + curtailment; final choice at the start of M2 | M2 |
| Unit commitment | MILP with fix-and-resolve for prices; grid run with the market commitment as lower bound; linearized UC as fallback | M6 |
| Heat demand | approximated from public temperature data | M4 |
| Working mode | one chat per macro step | README |

## 6. Data

| Data | Source (no key needed) | Weeks | Where |
|---|---|---|---|
| Observed price, TSO curtailment | organisers | training | `data/backcast/observed/` |
| Cross-border physical flows, scheduled exchanges | Energy-Charts `/cbpf`, `/cbet` | training | `workshop/interchange/2026-12-11_diagnostics/` |
| Measured generation by technology | Energy-Charts `/public_power` | training | `workshop/interchange/2026-12-11_wind-fit/` |
| TSO day-ahead wind forecast | Energy-Charts `/public_power_forecast` | training | same |
| Temperature | DWD open data / Open-Meteo | all of 2025 | M4 (to fetch) |
| Announced plant unavailability | EEX Transparency / TSOs | any | M4 (to check) |
| Maximum net positions | JAO Publication Tool | any | M5 (to check) |

Sign convention of the cross-border data: positive = import into Germany.

What the training weeks show so far (GWh per week):

| Week | Onshore measured / forecast / model | Offshore measured / forecast / model | Observed curtailment |
|---|---|---|---|
| 6–12 Jan | 3934 / 3961 / 4962 | 518 / 549 / 1077 | 322 |
| 23–29 Jun | 2771 / 2756 / 3001 | 539 / 558 / 1130 | 230 |

## 7. Rules and risks

- **Test week:** no observed outcomes of 15–21 September 2025 are fetched or opened (prices, flows,
  generation, curtailment, aggregates containing those days). Every fetch script for market data
  refuses September. Data known before the auction (forecasts, capacities, announced outages, trade
  limits) and weather are allowed for any week.
- **Overfitting:** parameters come from sources, not from sweeps against the training scores. The wind
  fit (M2) is the one deliberate fit on training data; after it, the training scores no longer check
  the wind independently. Measured output is after curtailment; feeding the observed curtailment into
  the fit would leak the scored series into the model.
- **Interactions:** M3, M4 and M6 all create must-run and negative prices. Each gets its own row in the
  score table; one is not tuned to compensate another.
- **Model limits:** no Norway, Sweden or other farther neighbours; one unit per node and carrier makes
  binary commitment too lumpy; capacities are annual means.
- **Resources:** a round of both weeks takes ~2 min (LP); MILP runs may take minutes per solve and must
  stay below the 15 GB memory limit (`-c2` if needed).
- **Shared repository:** `git pull --rebase` before every push; M6 changes shared workflow files, so tell
  the other group member first.
