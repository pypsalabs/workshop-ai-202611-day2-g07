# M2 follow-up: four options, their logic, decisions and parameters

**Decision 2026-12-11:** the group accepted the recommendation: **D done** (M2.3, see NOTES.md, with
fit modes in `workshop/wind_fit.yaml`), **then C** (January curtailment judged again after M4/M5),
B only if January is still off then. A not taken.

Starting point (after M2.2, commit `e72c58c`): wind energy matches the TSO forecast. January grid
curtailment fell to 8 GWh (observed 322). Calibrated wind lies below measured output in about half of
the hours, and offshore is capped at 4.2 GW. Numbers below come from `fit_hourly.csv` and
`options_preview.py` (fit only, no solve; output in `options_preview/`).

## What the data say before choosing

Mean over the period, GW: calibrated model minus measured output (forecast minus measured in brackets):

| Period | Obs. TSO curtailment | Onshore | Offshore |
|---|---|---|---|
| 6–8 Jan (curtailment high) | 3.7 | −0.9 (+0.9) | +0.1 (+0.5) |
| 9–12 Jan (calm) | 0.6 | +2.0 (−0.4) | +0.2 (−0.1) |
| 23–25 Jun (curtailment high) | 2.6 | −0.3 (+1.0) | +0.7 (+0.8) |
| 26–29 Jun | 0.5 | −1.5 (−0.9) | −0.3 (−0.4) |

1. **The January shortfall in curtailment hours is onshore, not offshore**, and it is a shift between
   days: the curve takes energy from the windy days (−0.9 GW) and leaves too much on the calm days
   (+2.0 GW). A single curve over `p_max_pu` cannot shift energy between days. The model's weather
   pattern sets that.
2. **Even perfect wind leaves little room for curtailment.** The forecast lies only about 1.4 GW above
   measured output on 6–8 January, while 3.7 GW were curtailed. Curtailment needs a congested grid, and
   that needs the thermal plants that run in the north in reality (lignite, CHP gas: M4) and the export
   limits (M5).

## Sensitivity of the fit, and what it means for an unknown week

The curves are used for a week nobody has seen (the test week, 15–21 Sep), so what matters is not how
well they fit the training weeks but how well they **transfer**. `sensitivity_offshore.py` refits with
other smoothing weights (0 … 1), other knots (3, 5, 7), the other target, and **leave-one-week-out**:
fit on one training week, evaluate on the other. That is the only out-of-sample check two weeks allow.
Output: `sensitivity/stats.csv`, `sensitivity.png`.

| | Offshore | Onshore |
|---|---|---|
| Hours at the top of the input range | **50 %** of hours with national CF > 0.8 (at the wake cap) | 2 % |
| Spread of f(0.5) over all variants | 0.24 – 0.33 (±17 %) | 0.41 – 0.46 (±6 %) |
| Spread of f at the top | 0.43 – 0.47 | **0.69 – 0.82** |
| Weekly energy over all forecast-target variants | 531 – 565 GWh (±3 %) | Jan 3967 – 4059, **Jun 2436 – 2715** |
| Jan-fit applied to Jun (out of sample) | 565 vs 558 GWh forecast (+1 %), RMSE 1.08 vs 1.05 GW in-sample | **2436 vs 2756 GWh (−12 %)**, RMSE 3.21 vs 2.33 GW |
| Jun-fit applied to Jan (out of sample) | 535 vs 549 GWh (−2 %), RMSE 0.95 vs 0.92 GW | 4037 vs 3961 GWh (+2 %), RMSE 3.46 vs 2.95 GW |

How to read this:

1. **Offshore: the shape is uncertain, the result is not.** Half of the hours sit at the cap, so f is
   determined there by one number (≈ 0.44, the mean forecast CF in windy hours), and this number is
   stable (0.43–0.47). The middle of the curve rests on few, widely scattered hours, which is why it
   moves with every choice; but those hours carry little energy, so weekly energy and RMSE barely move
   and the curve transfers between seasons (±2 %). The real limit for an unknown week is not the fit
   but the profile: whenever it is windy the model gives a flat 4.2 GW, so hourly timing in windy
   periods is missing (correlation 0.73–0.79). This is a profile problem (option B), not a fitting one.
2. **Onshore: sensitive to the season.** The two weeks want different curves (the June curve is
   higher in the middle and lower at the top). A curve from one season misses the other by up to
   12 % in energy. The combined curve is a compromise between winter and summer. September lies between
   them, but with two weeks there is no way to check this. Expect an error of the order of ±5–10 % in
   onshore energy for an unknown week.
3. **Smoothing weight:** offshore indifferent; for onshore it moves June energy by up to 8 % (0 → 1).
   0.03 is near the unpenalised fit (−2 %).
4. **Target max(forecast, measured)** shifts the offshore curve up by 7 % in both weeks: a systematic
   upward bias that would carry into every week (see option A).

## Decisions that bind every option

| # | Decision | Source |
|---|---|---|
| D1 | Fit target is wind availability *before* curtailment, here the TSO day-ahead forecast | M2 plan, group 2026-12-11 |
| D2 | Fit sample: scored hours of the two training weeks | M2 plan |
| D3 | No observed outcome of 15–21 Sep 2025; measured output only for the training weeks | AGENTS.md |
| D4 | Parameters from sources or physics, not by sweeping against the training scores | plan README |
| D5 | One change at a time, each with its own run, score row and commit | plan README |
| D6 | Do not tune one step to compensate another (e.g. raise wind to get curtailment back) | plan README |
| D7 | Offshore relocation (M2.1) stays; solar availability is not changed in M2 | M2 plan, group after M1 |
| D8 | Neighbours' wind unchanged (M2 changes German generators only) | M2 plan |

## Option A: fit to the hourly maximum of forecast and measured output

**Logic.** Output can never exceed availability, so measured output is a lower bound. Where the
forecast is below measured output (forecast error), the target is raised to measured output. In
curtailed hours measured output is reduced, so the forecast stays the target there.

**Decisions:** keeps D1 (still before curtailment) and extends it: the target becomes
`max(forecast, measured)`, which the group has to agree. Uses D2 and D3 (measured output of the training
weeks only). Fits D4 (a physical bound, not a score fit).

**Parameters and data:**

| Parameter | Value | From |
|---|---|---|
| target(t) | `max(Wind onshore/offshore forecast, measured)` per hour | `../2026-12-11_wind-fit/forecast_wind_*.csv`, `measured_generation_*.csv` |
| knots, smoothness | unchanged (onshore 0…1, offshore 0…0.8855; 0.03) | `fit_wind.py` |
| change | one line in `fit_wind.py` (`b = np.maximum(...)`), refit, rerun | — |

**Preview (fit only):**

| | forecast (now) | max(fc, measured) |
|---|---|---|
| Onshore energy Jan / Jun, GWh | 4056 / 2611 | 4168 / 2749 |
| Offshore energy Jan / Jun, GWh | 537 / 562 | 585 / 612 |
| f at full input, onshore / offshore | 0.753 / 0.442 | 0.746 / 0.471 |
| Offshore peak, GW | 4.2 | 4.5 |
| Wind hours below measured, Jan / Jun (of 168) | 69 / 107 | 45 / 93 |
| Residual vs obs. curtailment, correlation Jan / Jun | −0.50 / +0.42 | −0.54 / +0.43 |

**For:** cheap (seconds plus one 2-minute run), physically sound, fewer hours below measured.
**Against:** the maximum of two noisy series is biased upward: wind rises 3–9 % above both forecast and
measured. It does not change the pattern between days (January correlation stays negative), so it
will hardly bring back January curtailment.

## Option B: fix the profiles in the workflow (turbine, smoothing)

**Logic.** Correct the cause instead of mapping the symptom. The offshore turbine
`NREL_ReferenceTurbine_2020ATB_5.5MW` reaches rated power at 9.8 m/s. Turbines typical of German
offshore farms reach it at 12–13 m/s (SWT-3.6-107, V164), so the model saturates in most hours and the
curve has to cut 0.8855 down to 0.44. With a realistic power curve, or atlite's fleet smoothing, the
profile keeps hour-to-hour variation above about 4 GW. The curve then only needs to be a small
correction, which carries over to September more safely than a factor of 2.

**Decisions:** D1–D3 unchanged; the curves are refitted on the new profiles. D4 is satisfied if turbine
and smoothing are taken from the real fleet and the literature, not picked by score. **Conflicts with D8:**
`renewable:` settings apply to every country, so the wind of NL, BE, DK and PL changes too, which shifts
imports and exports. The group has to accept that, or the change has to be limited to Germany, which
the standard workflow does not support. D5: turbine and smoothing are two changes, each about 15 minutes.

**Parameters** (own config file, e.g. `config/config.m2-wind.yaml`, listed after
`config/config.backcast.yaml`, also for the hand-in):

| Parameter | Now | Candidates | From |
|---|---|---|---|
| `renewable: offwind-ac: resource: turbine` | `NREL_ReferenceTurbine_2020ATB_5.5MW` (rated 9.8 m/s, hub 120 m) | `Vestas_V164_7MW_offshore` (rated 13 m/s, hub 100 m), `Siemens_SWT_107_3600kW` (rated 12 m/s, hub 90 m) | atlite turbine library; German fleet types (WindGuard status report, PDF in `../2026-12-11_wind-fit/raw/`) |
| `renewable: offwind-ac: resource: smooth` | `false` | `true` (Andresen et al. 2015: η 0.95, Δv 1.27 m/s, σ 2.29 m/s) | atlite `windturbine_smooth` |
| `renewable: offwind-ac: correction_factor` | 0.8855 (flat wake) | unchanged, or 1.0 if smoothing is on (η 0.95 is already a fleet loss; keeping both counts losses twice) | PyPSA-Eur default; atlite |
| `renewable: onwind: resource: smooth` | `false` | `true`; acts on the onshore peaks, the cause of the January pattern | as above |
| refit | — | `fit_wind.py` on the new `backcast_2025.nc` | — |

**For:** addresses the cause, keeps hourly timing in windy hours, a smaller curve generalises better
to the test week. Onshore smoothing is the only option that acts on the pattern between days.
**Against:** about 15 minutes per change (`-c2`), changes the neighbours (D8), effect not known
beforehand, and smoothing is a generic correction from Danish data, not fitted to Germany. On the
curtailment days offshore is already about right on average (+0.1 GW), so the offshore turbine alone
will hardly help January.

## Option C: keep M2 as it is, recheck after M4 and M5

**Logic.** Wind energy is now right. The missing January curtailment is mostly missing congestion, not
missing wind (finding 2). M4 (must-run lignite and CHP gas in the north, plant costs) and M5 (published
NTC, export limits) are the steps that create congestion. Judge January curtailment again after them.

**Decisions:** keeps D1–D8 as they are; D6 in particular (no raising the wind to get curtailment
back).

**Parameters:** none. Criterion to reopen M2: after M4 and M5, January curtailment is still far
below observed **and** the residual in `fit_residual.png` still shows wind below measured output in the
curtailed hours. Then option B (onshore smoothing first).

**For:** no cost, no risk of fitting wind to curtailment, follows the plan's order.
**Against:** the offshore cap (4.2 GW) and the January pattern stay, also in the test week. The
January curtailment score stays bad until M4/M5.

## Option D: widen the fit sample to more weeks of 2025 (not September)

**Logic.** The weakness for an unknown week is the sample: 336 hours from two seasons, and onshore
already shows a seasonal difference (−12 % out of sample). The forecast is published before the
auction, and the model's `p_max_pu` exists for every hour of 2025 (`backcast_2025.nc`). A fit on, for
example, all of 2025 except September (about 7,300 hours) covers every season, including spring and
autumn, which are closest to the test week. Leave-one-month-out then gives a real estimate of the
error for an unknown week, instead of two numbers.

**Decisions:** **changes D2** (fit sample = training weeks), which the group has to agree. D1
unchanged (forecast target). D3: September is kept out of the fit entirely, although the forecast
itself would be allowed (it is known before the auction); this keeps the fetch guard simple and the
test week truly unseen. The training weeks remain in the sample, so their scores are still not an
independent check of the wind (as now). D4: no score is used, only the forecast.

**Parameters and data:**

| Parameter | Value | From |
|---|---|---|
| sample | all hours of 2025 except 1–30 Sep (or one week per month, if fetching is slow) | — |
| target | TSO day-ahead forecast onshore / offshore | Energy-Charts `/public_power_forecast`, `fetch_wind.py` with more windows, guard against September unchanged |
| p_max_pu, p_nom | year network, offshore relocated | `resources/de-backcast-2025/networks/backcast_2025.nc` |
| knots, smoothing | unchanged; check with leave-one-month-out | `fit_wind.py` |
| validation | leave-one-month-out RMSE and energy error per month | new, a few lines |

**For:** the most direct answer to "the model is used for an unknown week": less overfitting, all
seasons, a measured transfer error. Cheap: fetching a few minutes, fit about a minute, one run.
**Against:** changes D2; a year-round curve fits the two training weeks slightly worse, so their scores
may get a little worse (which is the honest price of generalising). It does not fix the offshore cap
or the January pattern (profile problems, option B).

## Summary

| | A: max(fc, measured) | B: turbine / smoothing | C: keep | D: fit on 2025 without Sep |
|---|---|---|---|---|
| Changes | target of the fit | profiles from the weather data | nothing | sample of the fit |
| Time | ~3 min | ~15 min per change + refit | 0 | ~10 min (fetch, fit, run) |
| Decisions touched | D1 extended | D8 broken (neighbours change) | none | D2 changed |
| Transfer to an unknown week | worse (upward bias +7 % offshore) | better (smaller correction) | as now (onshore ±5–10 %) | **best tested** (all seasons, measured error) |
| Fixes offshore cap | slightly (4.2 → 4.5 GW) | yes | no | no |
| Fixes January pattern | no | possibly (onshore smoothing) | no | no |
| Brings back Jan curtailment | hardly | hardly, without M4/M5 | via M4/M5 | via M4/M5 |

Recommendation, with the test week in mind: **D now** (cheap, reduces the seasonal risk of onshore and
measures the transfer error), **then C** (judge January curtailment after M4/M5), **B (onshore smoothing
first) only if** January is still off after M4/M5. Not A: its upward bias would carry into the test
week. The group decides.
