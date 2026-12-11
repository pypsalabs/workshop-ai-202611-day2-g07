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

- In-sample fit on 336 hours of winter and summer wind. After M2 the training scores are no longer an
  independent check of the wind input.
- The forecast has its own errors (it is below measured output on 6 January offshore). Measured output
  is after curtailment and was not fitted.
- Published sea split at 31.12.2024; 936 MW North Sea without feed-in at that date came online in
  2025. The model total (9.5 GW) is the annual mean.
- No observed data of September 2025 was used or fetched.

## Files

| File | Content |
|---|---|
| `fit_wind.py` | the fit and its figures (`pixi run python .../fit_wind.py [SMOOTH]`) |
| `../../wind_calibration.csv` | knots `carrier, x, y`, read by `calibrate()` |
| `fit_stats.csv`, `fit_hourly.csv` | weekly energy, peaks, RMSE; hourly national series |
| `fit_curves`, `fit_hourly`, `fit_residual` (.png, .pdf) | fitted curves; hourly before/after vs forecast and measured; residual vs observed TSO curtailment |
| `diag_1_relocation/` | M1 diagnostics after M2.1 (CSVs and overview report only) |
| `diag_2_curves/` | full M1 diagnostics after M2.2 |
| `OPTIONS.md`, `options_preview.py`, `options_preview/` | follow-up options; fit with target max(forecast, measured) |
| `sensitivity_offshore.py`, `sensitivity/`, `sensitivity.png/.pdf` | curve sensitivity (smoothing, knots, target) and leave-one-week-out |

Diagnostics with an output folder: `pixi run python workshop/interchange/2026-12-11_diagnostics/diagnostics.py <dir>`,
then `report.py <dir>`.
