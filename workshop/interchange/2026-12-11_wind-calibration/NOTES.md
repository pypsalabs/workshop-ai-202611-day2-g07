# Wind calibration (macro step M2, `workshop/plan/M2_wind.md`)

**Question:** Can German wind availability be brought to reality in `calibrate()`, for any week of 2025,
by (1) moving offshore capacity to the right sea and (2) one availability curve per technology?

## Decisions

- **Target of the fit: TSO day-ahead wind forecast** (Energy-Charts `/public_power_forecast`, before
  curtailment), chosen by the group on 2026-12-11. Not chosen: measured output + observed curtailment
  (would feed the scored series into the model) and hourly scaling to the forecast (needs the forecast
  of the test week; forecast errors enter the model).
- Fit sample: scored hours of both training weeks (2 × 168 h). Knots fixed in advance: onshore
  0, .1, .25, .45, .7, 1; offshore 0, .15, .3, .5, .7, 0.8855 (the wake factor, the maximum of offshore
  `p_max_pu`), flat above.
- **Smoothness penalty 0.03** on the change of slope between segments. Without it the least-squares
  curve has plateaus (onshore flat from 0.45 to 0.7, then a jump to 0.79), which no fleet power curve
  has. 0.03 is the smallest of the weights tried (0, 0.003, 0.01, 0.03, 0.1) at which every segment
  clearly rises; RMSE against the forecast barely changes (onshore Jun 2.42 → 2.57 GW). Chosen on curve
  shape and fit to the forecast, not on the training scores. Larger weights (0.1 to 1) make onshore
  nearly linear and take 9–11 % off June availability.

## What was done

1. **M2.1, relocation** (`relocate_offshore` in `workshop/calibration.py`): German offshore total kept
   (9.5 GW), Baltic share set to 1,831 / 9,222 (WindGuard, 31.12.2024), `p_nom`, `p_nom_min`,
   `p_nom_max` scaled pro rata per sea, all vintages. Baltic nodes 4.9 → 1.9 GW.
2. **M2.2, curves** (`fit_wind.py` → `workshop/wind_calibration.csv`; `apply_wind_curves` in
   `calibrate()`): `p_max_pu` of every German onwind / offwind generator mapped through `f`, both
   variants, neighbours unchanged. The fit reads `resources/.../backcast_2025.nc`, the network before
   `calibrate()`, so rerunning it does not depend on solved weeks.

Fitted curves (`x` → `f(x)`): onshore 0.1 → 0.107, 0.25 → 0.245, 0.45 → 0.392, 0.7 → 0.550,
1 → 0.753; offshore 0.15 → 0.097, 0.3 → 0.182, 0.5 → 0.282, 0.7 → 0.357, ≥ 0.8855 → 0.442.

## Result

| GWh per week (scored hours) | Jan before | Jan after | Jan forecast | Jan measured | Jun before | Jun after | Jun forecast | Jun measured |
|---|---|---|---|---|---|---|---|---|
| Onshore available | 4962 | 4056 | 3961 | 3934 | 3001 | 2611 | 2756 | 2771 |
| Offshore available | 1077 | 537 | 549 | 518 | 1130 | 562 | 558 | 539 |
| Onshore peak, GW | 55.8 | 42.6 | 44.7 | | 53.3 | 41.1 | 38.6 | |
| RMSE vs forecast onshore / offshore, GW | 7.3 / 3.4 | 3.1 / 0.9 | | | 4.3 / 3.6 | 2.6 / 1.0 | | |

Scores (`results/.../metrics_summary.csv`; full diagnostics in `diag_2_curves/`, relocation only in
`diag_1_relocation/`, compare with the M1 report `../2026-12-11_diagnostics/REPORT.md`):

| After | Jan price MAE | Jun price MAE | Jan curt. MAE | Jun curt. MAE | Jan curt. model / obs GWh | Jun curt. model / obs GWh |
|---|---|---|---|---|---|---|
| Baseline | 22.2 | 18.7 | 20.4 | 72.5 | 237 / 322 | 736 / 230 |
| M2.1 relocation | 22.2 | 18.7 | 23.0 | 60.7 | 220 / 322 | 650 / 230 |
| M2.2 curves | 25.9 | 19.6 | 44.9 | 29.7 | 8 / 322 | 352 / 230 |

Grid curtailment by technology after M2.2: Jan onshore 6, offshore 0, solar 2 GWh; Jun onshore 134,
offshore 55 (baseline 277), solar 164 GWh.

**In short:** wind going into the model now matches the forecast on weekly energy and much better per
hour. June curtailment drops from 3× to 1.5× observed. January grid curtailment almost disappears,
and the January price rises (bias +8.5 EUR/MWh) although it follows the observed price more closely
(correlation 0.83 → 0.90).

## M2.3: fit on 2025 without September, fit modes (group decision 2026-12-11, option D)

**Why:** the curves are used for an unknown week. Fitted on two weeks, the curve was biased low for the
rest of the year: out of sample, onshore −6 to −18 % and offshore down to −29 % in most months.

**What changed:**
- Target: TSO day-ahead forecast for all of 2025 except September (`fetch_forecast_2025.py`, forecast
  only, guard refuses September; 8,040 h, no gaps; agrees with the training-week files).
- Settings in `workshop/wind_fit.yaml`: `mode` trades resolution against robustness (robust: 3
  segments, smoothing 0.1; balanced: 5 segments, 0.03; resolution: 8–9 segments, 0.01), `seasonal`
  per technology (one curve, or winter Oct–Mar / summer Apr–Sep), `sample` (year / weeks).
  `fit_wind.py --compare` evaluates every mode by leave-one-month-out.
- `calibrate()` applies a curve to the hours whose month is in its `months` column.
- `workshop/wind_calibration.csv` is now an input of `solve_week` (config key
  `backcast: calibration_data`). Before, a new curve did **not** rerun the solves: Snakemake only
  tracked `calibration.py`.

**Choice of the mode, by the leave-one-month-out error** (mean / max |error| of monthly energy vs
forecast, mean hourly RMSE), not by the training scores:

| Mode | Onshore | Offshore |
|---|---|---|
| robust (3 segments, one curve) | 11.8 / 20.2 %, 2.89 GW | 11.0 / 18.1 %, 0.97 GW |
| balanced, one curve | 4.5 / 12.0 %, 2.36 GW | 11.5 / 21.4 %, 0.97 GW |
| **balanced, offshore seasonal (used)** | **4.5 / 12.0 %, 2.36 GW** | **7.7 / 14.4 %, 0.91 GW** |
| resolution (seasonal both) | 4.7 / 10.1 %, 2.39 GW | 8.0 / 14.6 %, 0.91 GW |
| two-week curve (M2.2), for reference | 10.9 / 18.1 % | 15.4 / 29.2 % |

- Robust underfits: 3 segments cannot follow the onshore curve. More knots (resolution) add nothing out
  of sample. Seasons cut the offshore error by a third (offshore yields less per unit of model
  availability in summer: summer curve 0.47 at the cap, winter 0.58). They do not help onshore, so
  onshore keeps one curve.
- Near the test week, out of sample: onshore August −7 %, October −1 %; offshore August −11 %, October
  +3 % (`fit_months.csv`). The test week (13–21 Sep) gets the summer offshore curve.

**Curves used:** onshore 0.1 → 0.122, 0.25 → 0.276, 0.45 → 0.431, 0.7 → 0.571, 1 → 0.714; offshore
winter 0.15 → 0.124, 0.5 → 0.347, ≥ 0.8855 → 0.579; summer 0.15 → 0.104, 0.5 → 0.280,
≥ 0.8855 → 0.469.

**Training weeks** (now out of the fit focus, the curve is for the year): onshore Jan 4193 / Jun 2808
GWh (forecast 3961 / 2756), offshore Jan 698 / Jun 594 (549 / 558). January 2025 was a month where the
year curve is +7 % (onshore) and +14 % (offshore) above the forecast. Offshore peak 5.5 GW (Jan) instead of
4.2. Scores almost unchanged against M2.2 (price MAE Jan 25.6 / Jun 19.6, curtailment MAE 43.8 / 29.8;
January curtailment 16 vs 322 GWh). Full diagnostics: `diag_3_year_seasonal/`.

## Time-series cross-validation of further levers (2026-12-11, no model change)

Group guidance: judge the fit on the hourly **time series**, not on monthly energy, and do not use
curtailment for the wind fit: it is an output of the market and grid runs, which are not calibrated yet
(M3–M5). So the target "measured output + curtailment" (lever 4) is dropped, and curtailment is no
yardstick for the wind.

`cv_timeseries.py`: leave-one-month-out on the hourly series (2025 without September, TSO forecast),
balanced knots. Mean over the 11 held-out months (spread between months: onshore RMSE ±0.54 GW,
offshore ±0.13 GW):

| Variant | Onshore RMSE | Onshore windy-hours RMSE | Offshore RMSE | Offshore windy-hours RMSE | Offshore Aug/Oct RMSE | Offshore abs. bias |
|---|---|---|---|---|---|---|
| one curve, no seasons | 2.36 | 3.41 | 0.97 | **1.02** | 0.95 | 0.32 |
| **used: offshore winter/summer (step)** | 2.36 | 3.41 | **0.91** | 1.10 | 0.96 | **0.22** |
| + capacity trend (Energy-Charts monthly installed capacity) | **2.32** | **3.37** | 0.91 | 1.09 | 0.96 | 0.20 |
| offshore cosine seasons (smooth, no switch date) | 2.36 | 3.41 | 0.93 | 1.09 | 0.94 | 0.25 |
| capacity + cosine seasons for both | 2.42 | 3.57 | 0.92 | 1.09 | 0.95 | 0.24 |

Reading:
- **No variant improves the hourly error by more than the spread between months.** The fleet-growth
  correction lowers the onshore bias (0.59 → 0.48 GW) but is worse in August/October (2.14 → 2.29 GW).
  Smooth seasons are no better than the step. Seasons for onshore make it worse.
- **The offshore seasons are borderline in the hourly view.** They reduce mean RMSE and bias (they fix
  the monthly level, the 11.5 → 7.7 % in monthly energy) but are worse in the windy hours (1.02 →
  1.10 GW) and equal near September. Whether to keep them is open for the group.
- **What remains is timing, not level:** hourly correlation 0.955 onshore, 0.85 offshore, the same for
  every variant. A curve on `p_max_pu` cannot change timing. For offshore, the saturated profile
  (50 % of hours at the cap) is the reason. The only lever left that acts on the time series is to fit
  offshore on the wind speed itself (lever 2): `wnd100m` of the 2025 cutout
  (`/data/europe/raw/data/cutout/archive/v1.0/europe-2025-sarah3-era5.nc`) and the cell weights per node
  (`resources/de-backcast-2025/availability_matrix_offwind-ac.nc`) are both in the workspace.

Files: `cv_timeseries.py`, `cv/cv_months.csv`, `cv/cv_summary.csv`, `cv_timeseries.png/.pdf`.
Capacity data: Energy-Charts `/installed_power?country=de&time_step=monthly` (raw JSON in `raw/installed/`).

## Reading the January result

The baseline's January curtailment (237 GWh) came from wind that did not exist: 9 GW too much on
average. With realistic wind, the model's grid no longer congests in January. Two reasons, both visible
in the figures:

1. **The model lacks the thermal must-run that loads the grid in reality.** Observed January lignite
   1.4 TWh and gas 1.3 TWh (CHP); after M2 the model runs lignite 0.7, gas 0.2 TWh and coal 2.2 TWh
   (observed 0.8). Where thermal plants run, and that they cannot be turned down, is M4. The same plant
   costs explain the January price bias. Do not tune the wind back up to recover curtailment.
2. **The curve cannot reproduce the windiest hours where they matter.** On 6–8 January, when the TSOs
   curtailed 4–7 GW, calibrated availability is *below* measured output (`fit_residual.png`,
   correlation −0.49 in January, +0.42 in June). Offshore is the clearest case: the model's offshore
   `p_max_pu` sits at the wake factor in most hours (low-wind turbine, 229 W/m²), so the curve maps all
   of them to one value, 4.2 GW, while measured output reached 6.5 GW. No curve on `p_max_pu` can put
   back timing information that the saturated profile lacks.

Done criteria of the plan: offshore available ≈ forecast ✓; June offshore curtailment far below 277 ✓
(55); January onshore peak near the forecast peak ✓ (42.6 vs 44.7 GW in the scored hours).
**Not met:** "≥ measured output in most hours". Calibrated availability is below measured in 82 / 116
of 168 onshore hours and 71 / 78 offshore hours (Jan / Jun). A least-squares fit to a forecast that
is about as large as measured output on average lies below it in roughly half the hours.

## Options for the group (not done)

Worked out with logic, decisions, parameters and a sensitivity / leave-one-week-out analysis in
[OPTIONS.md](OPTIONS.md) (four options A–D; recommended: D, widen the fit sample to 2025 without
September, then C). Short form:

- **Lower bound from measured output:** fit to `max(forecast, measured)` per hour. Output can never
  exceed availability, so this is physically sound, and the curve still holds for any week. It uses
  measured output of the training weeks only. Raises availability in the hours where real output
  exceeded the forecast, including 6–8 January.
- **Offshore profile in the workflow:** a turbine with higher specific power for offshore, or
  `renewable: offwind-ac: ... smooth: true`, gives the profile real hour-to-hour variation above 4 GW.
  It rebuilds profiles from the 7 GB weather file, about 15 minutes per change (`-c2`), then refit.
- Or keep M2 as it is and judge January curtailment again after M4 (must-run) and M5 (borders).

## Caveats

- Since M2.3 the fit uses 2025 without September (8,040 h); the training weeks are part of it, so
  their scores are still not an independent check of the wind. Leave-one-month-out is the check.
- The offshore error still swings between months (−11 to +14 % out of sample): one curve per season
  cannot fix the saturated profile (option B).
- The forecast has its own errors (it is below measured output on 6 January offshore). Measured output
  is after curtailment and was not fitted.
- Published sea split at 31.12.2024; 936 MW North Sea without feed-in at that date came online in
  2025. The model total (9.5 GW) is the annual mean.
- No observed data of September 2025 was used or fetched.

## Files

| File | Content |
|---|---|
| `fit_wind.py` | the fit and its figures (`pixi run python .../fit_wind.py [--mode M] [--compare]`) |
| `../../wind_calibration.csv` | knots `carrier, x, y`, read by `calibrate()` |
| `fit_stats.csv`, `fit_hourly.csv` | weekly energy, peaks, RMSE; hourly national series |
| `fit_curves`, `fit_hourly`, `fit_residual` (.png, .pdf) | fitted curves; hourly before/after vs forecast and measured; residual vs observed TSO curtailment |
| `diag_1_relocation/` | M1 diagnostics after M2.1 (CSVs and overview report only) |
| `diag_2_curves/` | full M1 diagnostics after M2.2 |
| `diag_3_year_seasonal/` | full M1 diagnostics after M2.3 (current model) |
| `fetch_forecast_2025.py`, `forecast_wind_2025_without_september.csv` | TSO forecast 2025 without September |
| `../../wind_fit.yaml` | fit settings: mode (robust / balanced / resolution), seasons, sample |
| `fit_months.csv`, `fit_months` (.png/.pdf) | monthly error: leave-one-month-out vs two-week curve |
| `fit_modes.csv`, `fit_modes_summary.csv`, `fit_modes` (.png/.pdf) | out-of-sample error per fit mode (`fit_wind.py --compare`) |
| `OPTIONS.md`, `options_preview.py`, `options_preview/` | follow-up options; fit with target max(forecast, measured) |
| `sensitivity_offshore.py`, `sensitivity/`, `sensitivity.png/.pdf` | curve sensitivity (smoothing, knots, target) and leave-one-week-out |

Diagnostics with an output folder: `pixi run python workshop/interchange/2026-12-11_diagnostics/diagnostics.py <dir>`,
then `report.py <dir>`.
