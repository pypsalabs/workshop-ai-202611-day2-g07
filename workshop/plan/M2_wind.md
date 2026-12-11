# M2 – Offshore placement and wind availability, onshore and offshore

Run order: 1st after M1 (see README). Status: **done** 2026-12-11, see `workshop/interchange/2026-12-11_wind-calibration/NOTES.md`.

## Goal
The model's wind is too high: offshore available ×2.1 the measured output in both training weeks,
onshore ×1.3 in January (too peaky: 56 GW model vs 44 GW measured on 6 January) and ×1.1 in June. Fix it
in `workshop/calibration.py`, for every week including the test week, in two changes (each its own run,
score row and commit):

1. **Offshore capacity to the right sea.** Model: 4.9 GW at Baltic nodes, 4.6 GW North Sea. Published:
   Baltic 1,831 MW, North Sea 7,391 MW (WindGuard, 31.12.2024). Keep the German total (9.5 GW), set the
   Baltic share to 1,831 / 9,222 and scale the nodes of each sea pro rata (`p_nom`, all vintages).
2. **One availability curve per technology**, applied element-wise to every German wind generator:

       p_max_pu_cal[g,t] = f_on (p_max_pu[g,t])   for onwind
       p_max_pu_cal[g,t] = f_off(p_max_pu[g,t])   for offwind-ac/dc/float

   Neighbours unchanged, both variants, every week.

## Decisions already taken
- Fit sample: the two whole training weeks (scored hours, 2 × 168 h).
- Fit target: wind availability **before curtailment**, without an ENTSO-E key.
- Offshore relocation is part of M2 (not optional); it comes before the fit, and `f_off` is fitted on the
  relocated capacities.
- Solar: availability not adapted; no grid-caused solar curtailment is handled in M3, not here.

## To decide at the start of the chat
1. **Target:** (1) TSO day-ahead wind forecast (recommended), or (2) measured output + observed
   curtailment. Against (2): the observed curtailment is the scored series (leaks the target into the
   model), wind and solar together, TSO only.
2. **Alternative to consider (group's call):** the TSO day-ahead forecast is published before the
   auction, so it is allowed for every week, including the test week. Instead of a fitted curve, the
   German wind could be scaled hourly to the forecast (`p_max_pu × forecast(t) / model(t)`, per
   technology). + No fit on training weeks, hourly correct in any week. − Needs the forecast for 13–21
   September (fetch script has a guard that refuses all of September and must be narrowed to *forecast
   only*, with a note; observed outcomes of that week stay forbidden), national total only (the model
   keeps its spatial pattern), forecast errors enter the model. If chosen, record it in NOTES.md and
   README.

## Prepared data (`workshop/interchange/2026-12-11_wind-fit/`)
| File | Content |
|---|---|
| `forecast_wind_<monday>.csv` | TSO day-ahead forecast, `Wind onshore`, `Wind offshore`, hourly UTC, MW (before curtailment) |
| `measured_generation_<monday>.csv` | measured public net generation, all types, hourly UTC, MW (after curtailment) |
| `offshore_by_sea_reference.csv` | published split per sea and state with source (WindGuard 2024, PDF in `raw/`) |
| `offshore_nodes_model.csv` | German offshore `p_nom` per connection node, sea, coordinates, relocated `p_nom` |
| `offshore_relocation_effect.csv` | weekly available offshore energy now vs after relocation vs forecast/measured |
| `prepare_offshore.py` | makes the last two files (`pixi run python ...prepare_offshore.py`) |
| `fetch_wind.py` | Energy-Charts fetch, training weeks + lead-in, September guard (`python -I`) |

Sea of a node: Baltic if the connection bus lies east of 10.0 °E (Lubmin, Rostock area: buses DE0 37, 62,
54, 90), else North Sea (DE0 35, 36, 86, 44, 18, 99).

What the preparation shows (scored hours, GWh per week):

| Week | Offshore available now | after relocation only | forecast | measured |
|---|---|---|---|---|
| 6–12 Jan | 1077 | 1051 | 549 | 518 |
| 23–29 Jun | 1130 | 1104 | 558 | 539 |

| Week | Onshore measured / forecast / model | Obs. TSO curtailment |
|---|---|---|
| 6–12 Jan | 3934 / 3961 / 4962 | 322 |
| 23–29 Jun | 2771 / 2756 / 3001 | 230 |

**Relocation alone lowers offshore energy by only 2–3 %.** The factor of 2 is in the profile (low-wind
turbine, flat wake factor), so `f_off` does the main work; relocation mainly puts the power at the right
grid nodes (North Sea connections in Lower Saxony and Schleswig-Holstein), which matters for grid
curtailment. Forecast − measured correlates with observed curtailment (0.36 Jan, 0.58 Jun).

## Tasks
1. Decide the target (and whether to take the forecast alternative); record in NOTES.md of a new
   interchange folder `workshop/interchange/<date>_wind-calibration/`.
2. **Relocation** in `calibrate()`: constants `OFFSHORE_BALTIC_MW = 1831`, `OFFSHORE_NORTHSEA_MW = 7391`
   (source in a comment), sea by bus longitude (> 10.0 °E = Baltic), scale German `offwind*` `p_nom`
   (and `p_nom_min/max` if set) per sea so that the German total stays and the Baltic share is
   1831/9222. Rerun `backcast_all`, `diagnostics.py`, `report.py`; score row; commit.
3. **Fit** `fit_wind.py` (new folder): `p_max_pu` per generator from the **uncalibrated** week networks
   (baseline `solved_grid.nc`; `p_max_pu` is not changed by the relocation), weights = relocated `p_nom`
   for offshore. Minimise Σ_t ( Σ_g p_nom_g · f(p_max_pu[g,t]) − target(t) )². `f` monotone
   piecewise-linear, ~5 knots on [0,1], `f(0)=0`, `f ≤ 1`; `scipy.optimize.lsq_linear` on non-negative
   slope increments. Onshore and offshore separately. Knots to `workshop/wind_calibration.csv`
   (`carrier, x, y`).
4. `calibrate()`: read the CSV (path relative to `calibration.py`), `np.interp` on the German onwind and
   offwind columns of `n.generators_t.p_max_pu`, clip to [0,1]; both variants.
5. Plots (workshop style): model vs target national output with the fitted curve (one panel per
   technology); hourly series before/after with measured and forecast; residual with observed-curtailment
   hours marked.
6. Rerun `backcast_all`, `diagnostics.py`, `report.py`; score row in `README.md`; NOTES.md; commit, push.

## Done when
- Calibrated national availability ≈ target on average and ≥ measured output in most hours; the remaining
  gap sits in hours with curtailment.
- In the M1 report: offshore available ≈ forecast (now ×2.1), offshore curtailment in June far below the
  baseline 277 GWh, onshore peak in January near 48 GW (forecast peak) instead of 56 GW.
- Scores recorded, NOTES.md written, committed and pushed.

## Caveats to state in NOTES.md
In-sample fit on 336 hours of winter and summer wind; after M2 the training scores are no longer an
independent check of the wind. Measured output is after curtailment; the forecast has its own errors.
The published sea split is at 31.12.2024 (936 MW North Sea installed without feed-in at that date came
online during 2025; the model total of 9.5 GW is the annual mean). No observed data of September 2025.
