# M2 – Wind availability, onshore and offshore

## Goal
The model's wind is too high (offshore ~2×, onshore too peaky). Calibrate in `workshop/calibration.py`
with one curve per technology, applied element-wise to every German wind generator:

    p_max_pu_cal[g,t] = f_on (p_max_pu[g,t])   for onwind
    p_max_pu_cal[g,t] = f_off(p_max_pu[g,t])   for offwind-ac/dc/float

`p_nom` unchanged, neighbours unchanged, applied in both variants and every week (including the test week).

## Group decisions
- Fit sample: the **two whole training weeks** (scored hours, 2 × 168 h).
- Fit target: wind availability **before curtailment**, from data available without an ENTSO-E key:
  1. **TSO day-ahead wind forecast** (preferred), or
  2. measured output + curtailment.
- **Open, to decide at the start of the chat:** option 1 or 2. Recommendation: 1 as target,
  2 only as a sensitivity check (reasons below).

## Data already fetched (`workshop/interchange/2026-12-11_wind-fit/`)
- `fetch_wind.py`: Energy-Charts, no token, training weeks + lead-in only, September guard.
- `measured_generation_<monday>.csv`: measured public net generation, hourly, UTC, MW (after curtailment).
- `forecast_wind_<monday>.csv`: TSO day-ahead forecast, columns `Wind onshore`, `Wind offshore`,
  hourly, UTC, MW. Published before the auction, not reduced by redispatch.

First comparison (scored hours, GWh per week; model = baseline `p_max_pu·p_nom` in DE):

| Week | Onshore meas / forecast / model | Offshore meas / forecast / model | Obs. TSO curtailment |
|---|---|---|---|
| Jan | 3934 / 3961 / 4962 | 518 / 549 / 1077 | 322 |
| Jun | 2771 / 2756 / 3001 | 539 / 558 / 1130 | 230 |

- Peak wind: Jan measured 47.0, forecast 48.5, model 64.1 GW; Jun 37.1 / 41.8 / 61.7 GW.
- Forecast − measured correlates with observed curtailment (0.36 Jan, 0.58 Jun). In hours with > 2 GW
  observed curtailment the forecast is 0.8 GW (Jan) / 2.1 GW (Jun) above measured; in June hours
  without curtailment it is 0.9 GW below measured (forecast error). A noisy but usable pre-curtailment proxy.
- Option 2 drawbacks: observed curtailment (`data/backcast/observed/`) is wind + solar together (no
  onshore/offshore split), TSO only, and it is the **scored series**: using it in the fit leaks the
  scoring target into the model. If used, split it pro rata to wind/solar availability and flag it in NOTES.md.

## Adaptations after M1 (2026-12-11)
- M1 numbers: offshore available ×2.1 measured in both weeks; onshore ×1.3 (Jan), ×1.1 (Jun).
- **Offshore relocation (task 5) is no longer optional:** move `p_nom` from Baltic to North Sea nodes by
  installed capacity per sea first, then fit `f_off`.
- Done-check in the M1 report: offshore curtailment in June (baseline 277 GWh) drops clearly.
- **Solar is not calibrated for curtailment.** See the group decision in M3 (no grid-caused solar
  curtailment). Solar availability is still ×1.5 (Jun) to ×2.6 (Jan) of measured output, which affects
  price and exports. **Open:** whether to correct it at all (likely partly rooftop self-consumption, in
  neither measured output nor ENTSO-E load); if yes, only from published statistics, not fitted to the
  two weeks.

## Tasks
1. Decide target (option 1 or 2) with the person; record it in NOTES.md.
2. `fit_wind.py` (same folder): model availability per generator from the **uncalibrated** week networks
   (`solved_grid.nc` of the baseline, or rebuild with `calibrate` disabled). Fit `f` so that the **national
   sum** matches the target: minimise Σ_t ( Σ_g p_nom_g · f(p_max_pu[g,t]) − target_MW(t) )².
   `f` monotone piecewise-linear, ~5 knots on [0,1], `f(0)=0`, `f ≤ 1`; solve with
   `scipy.optimize.lsq_linear` (non-negative slope increments). Separate fits for onshore and offshore.
   Write knots to `workshop/wind_calibration.csv` (columns `carrier, x, y`).
3. `calibrate()`: read the CSV (path relative to `calibration.py`), `np.interp` on the DE onwind and
   offwind columns of `n.generators_t.p_max_pu`, clip to [0,1].
4. Plots: scatter model vs target national output with fitted curve (one panel per technology);
   hourly series before/after with measured and forecast; residual with observed-curtailment hours marked.
5. Optional, before the fit: move offshore `p_nom` from Baltic to North Sea nodes by real farm capacity
   per sea (installed capacity is allowed data); refit `f_off` after the move.
6. Rerun `backcast_all` and M1 diagnostics; add a row to the score table in `workshop/plan/README.md`.

## Done when
National calibrated availability ≈ target on average and ≥ measured output in most hours; the remaining
gap sits in hours with curtailment. Scores recorded, NOTES.md written, committed and pushed.

## Caveats to state in NOTES.md
In-sample fit on 336 hours of winter and summer wind; training scores after M2 are no longer an
independent check of the wind. Measured output is after curtailment, the forecast has its own errors.
Do not fetch any data of September 2025 for a robustness check.
