<!-- Overall plan as approved on 2026-12-11. The macro-step files (M1..M7) are the working version and take precedence where they differ. -->

# Plan: market + grid runs and diagnostics for the two training weeks

## Context
The group wants, for 6–12 Jan and 23–29 Jun 2025: a day-ahead market run, a grid run,
curtailment from the difference of the two (split into onshore wind, offshore wind and solar),
a comparison with the observed price and curtailment, and plots of the input time series,
the cross-border import/export, the prices and the curtailment.

Most of this already exists and needs **no new model code**:
- `solve_week` ([rules/backcast.smk](rules/backcast.smk), [scripts/backcast/solve_week.py](scripts/backcast/solve_week.py))
  solves each week twice. `market` merges DE+LU into one copper plate (`merge_price_zone`) and
  `grid` keeps every line limit. Both apply `workshop/calibration.py` first.
- `backcast_metrics` ([scripts/backcast/compute_metrics.py](scripts/backcast/compute_metrics.py)) computes
  price = zone price of the market run and curtailment = grid minus market (summed over all VRE,
  clipped at 0). It scores against `data/backcast/observed/` and writes `comparison.png`.
- The baseline solves for both weeks are already current in `results/de-backcast-2025/backcast/weeks/`.
- Input availability and capacity plots exist in `workshop/interchange/2026-12-11_inputs/plot_inputs.py`.

Missing: curtailment by technology, cross-border flows (model and observed), and one
diagnostics script that makes all the plots after each run. The scored quantities in
`compute_metrics.py` stay as they are (AGENTS.md).

## Step 1 – Solve both weeks (existing workflow)
```bash
pixi run snakemake backcast_all -c4 --configfile config/config.backcast.yaml
```
Under 2 minutes. If `calibration.py` is unchanged, Snakemake reports nothing to do.

## Step 2 – Fetch the observed cross-border data (training weeks only)
New script `workshop/interchange/2026-12-11_diagnostics/fetch_crossborder.py`:
- Energy-Charts public API (no token): `https://api.energy-charts.info/cbpf?country=de&start=…&end=…`
  (physical flows) and `/cbet?country=de&start=…&end=…` (scheduled commercial exchanges).
- **A hard-coded list of allowed windows:** the two training weeks plus their lead-in days. The script
  refuses any date range that touches 15–21 Sep 2025.
- Saves raw JSON to its own folder `…/raw/` (untrusted data). Parse with `python -I` and write
  `crossborder_{physical,commercial}_<monday>.csv`: hourly, UTC, one column per neighbour in GW,
  positive = import to DE. Quarter-hour values are averaged to hours.
- Expect DE borders the model lacks (NO, SE). Keep them as a separate "not modelled" column so
  the gap is visible and isn't silently dropped.

## Step 3 – Diagnostics script
New `workshop/interchange/2026-12-11_diagnostics/diagnostics.py`, run from the repo root with
`pixi run python …`. For each training week it loads `solved_market.nc`, `solved_grid.nc`,
`predictions.csv` and the observed CSVs. It writes PNG (300 dpi) and PDF into a `<monday>/` subfolder.
It reuses:
- `curtailment()` and `zone_price()` from `scripts/backcast/compute_metrics.py` (imported, not copied)
- `week_window()` from `scripts/backcast/common.py` to keep only the scored hours
- `studystyle` (`st.use()`, `st.GROUPS`, `st.by_group`, `st.line`, `st.legend_squares`), following the plot-style skill.
  Observed is drawn in ink `#222222` and the model in blue `#0072B2`.

Figures:
1. **Inputs**: DE load, available onshore/offshore/solar (`p_max_pu·p_nom`) and residual load,
   hourly in GW. Extends `plot_inputs.py` with load and residual load rather than duplicating it.
2. **Generation mix**: stacked dispatch in DE by technology group, in two panels (market run and
   grid run), from `n.statistics.energy_balance` grouped by `st.by_group`.
3. **Curtailment by technology**: for onwind, offwind-ac/dc/float and solar, the grid run minus the market run,
   clipped at 0 per technology. Hourly stacked areas plus daily bars against the observed daily total.
   The note states that the per-technology sum can differ slightly from the scored total, which is
   clipped once over all carriers.
4. **Prices**: the hourly model price against observed (as in `comparison.png`), plus a price duration
   curve and the count of negative-price hours.
5. **Import/export per neighbour**: model net flow per border (Lines + Links whose ends lie in DE/LU and
   one neighbour, summed `p0` with the sign set to import into DE). Small multiples, one panel per
   neighbour. Market run against commercial exchanges, grid run against physical flows. Weekly net
   import in a bar chart.
6. A CSV per week with all the series behind the figures, and a summary table of weekly totals
   per technology and border.

`NOTES.md` in the folder follows `workshop/interchange/README.md`: the question, what was done,
the result in 1–2 sentences, and the files.

## Step 4 – Calibration options (after the diagnostics exist, one change at a time)

Every parameter is a named constant at the top of `workshop/calibration.py`. The file is a Snakemake
input, so editing it reruns the solves. Values come from the literature or from published data known
before the auction. None is fitted to the observed price or curtailment. After each option: run
`backcast_all`, run `diagnostics.py`, and record the scores in `NOTES.md`, then commit.

Findings from the network (pypsa 1.2.4): thermal units have `p_min_pu=0`, `start_up_cost=0` and
`min_up_time=0`, and none is committable. DE has one unit per node and carrier (CCGT 96, OCGT 100,
coal 29, lignite 17, oil 100, biomass 100). Cross-border: 19 AC lines (AT, CH, CZ, DK, FR, LU, NL, PL)
and 2 DC links (BE, DK).

### 4a – Unit commitment (MILP), market run solved first, its commitment as lower bound in the grid run
- **`calibrate()`**: set `committable=True` for lignite, coal, CCGT and nuclear (DE and neighbours).
  OCGT, oil and biomass stay LP, which keeps the binaries at about 150 units × 216 h. Set
  `p_min_pu`, start-up cost, ramp limits, `min_up_time` and `min_down_time` from PyPSA-Eur's own
  **`data/unit_commitment.csv`** (already in the repo): p_min_pu OCGT 0.2, CCGT 0.45, coal 0.38,
  lignite 0.5, nuclear 0.5; min up 0/4/8/8/10 h; start-up cost 24/60/49/49/250 EUR/MW (multiply by
  `p_nom` for `start_up_cost`). Read the file instead of hard-coding the values. Literature values
  (e.g. DIW Data Doc. 68) are the cross-check.
- **Caveat:** one unit per node and carrier is an aggregate of several plants, so a binary
  on/off for the whole aggregate overstates lumpiness. Optional refinement: split a node's
  aggregate into `n_units` = p_nom / typical block size, as clustered UC with integer status. Kept
  as a later step.
- **`solve_week.py` (shared workflow, small change)**, variant `market`:
  1. Solve the MILP. Add `MipGap` (e.g. 0.005) and `TimeLimit` to `solver_options: copt-backcast`
     in the config, since barrier/crossover settings are LP-only and are ignored for MIP.
  2. Fix the commitment: for committable units, `p_max_pu ← status·p_max_pu`,
     `p_min_pu ← status·p_min_pu`, `committable=False`. Then re-solve as an LP. Prices come from this LP.
     Start-up costs shape the commitment but not the price, which is the standard approach.
  3. Save `status` in the exported network (`generators_t.status`) for the grid run.
- **`rules/backcast.smk`**: `solve_week` for `grid` gets `solved_market.nc` of the same week as an input
  (an input function keyed on the `variant` wildcard). The grid run therefore starts after the market run.
- **`solve_week.py`**, variant `grid`: still a MILP with the same committable units, but the market
  commitment is a **lower bound**: `status_grid[g,t] ≥ status_market[g,t]`. The bound is added in
  `extra_functionality` inside `solve_week.py` (always, independent of the group's hook), either as
  a constraint on `m.variables["Generator-status"]` or by raising that variable's lower bound to the
  market status. Units committed by the market stay on (at least `p_min_pu`), and the grid run may
  start additional units, as redispatch can. No fixed re-solve is needed in the grid run, because only
  its dispatch (curtailment) is used, not its prices.
  - Consequence for curtailment: the market's must-run of committed units also binds in the grid run.
    Grid-caused curtailment therefore includes cases where committed thermal units cannot be
    backed down behind a congestion, which is the redispatch situation the TSO data reflects.
  - Feasibility: the bound only forbids switching off, and load shedding at 4000 EUR/MWh plus VRE
    curtailment keep every hour feasible. `min_up_time` and `min_down_time` interact with the bound,
    so a unit started extra in the grid run must respect its own minimum times.
  - Match units by name: `drop_unused` and `calibrate` run identically in both variants, so the names
    agree. `merge_price_zone` removes only lines, not generators. Assert that the index sets agree.
  - Also applies to `backcast_test`.
- A config switch `backcast: unit_commitment: true|false` keeps the plain LP baseline available.
- Runtime: probably 1–5 min per MILP. Check memory against the 15 GB limit and use `-c2` if needed.

### 4b – Minimum stable load and must-run without full UC
Covered by `p_min_pu` in 4a. Optional addition: a winter CHP must-run as a time-varying
`generators_t.p_min_pu` for CCGT, coal and biomass in DE, derived from the heating-degree hours of
the model's own temperature input. That makes it a rule for any week, not a fit.

### 4c – Export limit falling with high renewable infeed
- In `data/custom_extra_functionality.py` (the hook already gets `snakemake.wildcards.variant`), add one
  constraint per snapshot: DE+LU net export ≤ `E_max(t)`, summed over the 19 lines (`Line-s`) and
  2 links (`Link-p`) with the sign set to export from DE.
- **Source of `E_max(t)`:** preferably JAO's published flow-based maximum net position of DE-LU per
  hour. It is published before the day-ahead auction, so it is allowed for the test week too. It is
  fetched by a script like Step 2's, for training and test weeks alike.
  - **Fallback rule:** `E_max(t) = E0 − k · max(0, VRE_avail(t)/load(t) − θ)`. Its inputs are the model's
    own available VRE and load, which are forecastable. `E0`, `k` and `θ` come from published NTC values,
    not from the observed flows.
- Apply the constraint in both runs: cross-border schedules are fixed after the auction.

### 4d – Import capability: lower `s_max_pu` on cross-border lines
- In `calibrate()`: `n.lines.loc[crossborder, "s_max_pu"] = X_BORDER` (e.g. 0.5 instead of 0.7), with
  the lines selected by bus country (DE/LU on exactly one end). Interior lines stay at 0.7.
- `s_max_pu` is symmetric, so it caps exports too. An asymmetric import cap goes in the same
  constraint as 4c (net import ≥ −I_max(t)). If the JAO maximum net positions are used, they replace
  4d altogether.

### 4e – Wind availability from measured 2025 output (onshore too peaky, offshore ~1.5× too high)
Measured data is not in the workspace; BACKCAST.md only quotes the resulting CFs (offshore 0.48 model
vs 0.32 measured, onshore 0.18 both). Source: **Energy-Charts `/public_power?country=de`**, series
"Wind onshore" and "Wind offshore" (BNetzA/SMARD; no token, same API as the organisers). SMARD
download is the fallback.

**Group decision:** fit on the **two whole training weeks**, with one curve per technology applied
element-wise to each generator's availability:
`p_max_pu_cal[g,t] = f_on(p_max_pu[g,t])` for onwind and `f_off(p_max_pu[g,t])` for
offwind-ac/dc/float, DE generators only.

**Fetch** (`workshop/interchange/2026-12-11_wind-fit/fetch_wind.py`): only the two training weeks
plus lead-in, 4–12 Jan and 21–29 Jun 2025, so September is never requested. A guard in the
script refuses any other range. Raw JSON goes to its own `raw/` folder and is parsed with `python -I`.
Output `measured_wind_<monday>.csv`: hourly MW for onshore and offshore, UTC, averaged from quarter hours.

**Fit** (`fit_wind.py`, run once by hand; writes `workshop/wind_calibration.csv`, which `calibrate()` reads):
- Model availability per hour from the uncalibrated week networks (`p_max_pu` and `p_nom` of the DE
  onwind/offwind generators), over the scored hours of both weeks (2 × 168 h).
- Because `f` acts on each node's `p_max_pu` while the measured output is national, fit `f` so that the
  **national sum** matches: minimise Σ_t ( Σ_g p_nom_g · f(p_max_pu[g,t]) − measured_MW(t) )².
  This stays consistent with the element-wise application. (Fitting on the national CF and then
  applying it per node would be biased, because `f` is non-linear.)
- Form of `f`: monotone piecewise-linear with ~5 knots on [0, 1], `f(0)=0`, `f(x) ≤ 1`. That has enough
  shape to flatten onshore peaks (~0.78 model → 0.55–0.60 measured) and to lower offshore, while
  having few parameters for 336 hours. Use `scipy.optimize.lsq_linear` with monotonicity enforced by
  non-negative slope increments. Save the knots per technology.
- Plots (workshop style): scatter of model against measured national output with the fitted curve, one
  panel each for onshore and offshore; hourly time series before and after the fit with measured output,
  per week; the fit residual with hours of observed TSO curtailment marked.

**Apply in `calibrate()`** (both variants, any week, including the test week): read the knots and use
`np.interp(p_max_pu, knots_x, knots_y)` on the DE onwind and offwind columns of `n.generators_t.p_max_pu`.
Read the CSV with a path relative to `calibration.py`. `p_nom` stays unchanged, and neighbours keep
their profiles.
  - Optional, before the fit: move offshore `p_nom` from Baltic to North Sea nodes according to farm
    capacities per sea (installed capacity is allowed data). If done, fit `f_off` after the move.

**Caveats to state in NOTES.md (group decision, flagged per AGENTS.md):**
- Measured output is after curtailment. Hours with TSO curtailment (322 GWh in Jan, 230 GWh in Jun,
  mostly wind) and negative-price hours pull `f` down, so part of the curtailment ends up in the profile
  and the grid run produces less of it. The residual plot quantifies this.
- The fit uses the training weeks, so it is in-sample, and only 336 hours of winter and summer wind.
  The training scores after 4e are no longer an independent check of the wind fit.
- Optional robustness check (no change to the fit): compare the fitted curve with the measured output of
  a few other 2025 weeks, never September.

**Check:** after the fit, the national model availability lies at or above the measured output in most
hours, the mean CF per technology is close to measured, and the remaining gap sits in curtailment
hours. Then rerun `backcast_all` and record the scores.

### Order and comparison
Baseline → 4e (wind, the biggest known input error, fixed first) → 4d → 4c → 4a (+4b). Each step gets its own commit and a row in a score table in `NOTES.md`
(price MAE, bias, negative-price hours, curtailment daily MAE, net import per border).

## Points to flag to the group (not tuned)
- Observed flows include NO and SE, which the model doesn't have, so the model's import balance
  can't match without them.
- The observed curtailment covers only TSO-ordered measures. The model curtailment by technology is
  a diagnostic, not a new scored quantity.
- The flow and price comparisons are for diagnosis. Fitting `calibrate()` to them is overfitting.
  This applies to UC parameters, `X_BORDER` and the export rule too: take their values from sources
  and do not sweep them against the training scores.
- 4a changes the shared `solve_week.py` and `rules/backcast.smk`. Tell the other group member before
  pushing.

## Verification
1. `pixi run snakemake backcast_all -c4 --configfile config/config.backcast.yaml -n` shows the workflow is current.
2. Run `fetch_crossborder.py`. Check 216 hourly rows per week (9 days, lead-in included), no NaNs,
   and that a request for September raises an error.
3. Run `diagnostics.py`. The totals of the technology curtailment are within rounding of
   `curtailment_model_gwh` in `metrics.csv`. The price series equals `predictions.csv`. The flows of
   the market and grid runs balance: DE generation − load − storage ≈ net export.
4. Look at every PNG and compare it with the baseline numbers in BACKCAST.md (Jan 237 GWh, Jun 736 GWh).
5. Commit the scripts, CSVs, PNGs and NOTES.md (not the raw JSON). Run `git pull --rebase`, then push.
6. For unit commitment, check the solver log: a MIP gap within the setting, the fixed-LP prices with no NaN,
   `status_grid ≥ status_market` in every hour (count and list hours where the grid run committed more), the MILP runtime and peak memory noted.
   Also check that `backcast_test` still runs end to end. Run it only for the predictions; do not look
   at any observed September data.
7. For the export constraint: in the diagnostics flow plot, net export ≤ E_max(t) in every hour.
