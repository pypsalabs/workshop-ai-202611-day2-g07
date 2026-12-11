# M2c – Wind availability from the time series (sequential options, with subagents)

Status: **proposed** 2026-12-11, not started. One macro step = one chat. Start line:

> Read `AGENTS.md`, `workshop/BACKCAST.md`, `workshop/plan/README.md` and `workshop/plan/M2c_wind_timeseries.md`
> and carry out that macro step.

## Why

After M2.3 the wind curves get the level right but not the timing. Hourly leave-one-month-out against
the TSO forecast (`workshop/interchange/2026-12-11_wind-calibration/NOTES.md`, "Time-series
cross-validation"): RMSE onshore 2.36 GW, offshore 0.91 GW, hourly correlation 0.955 / 0.85 for **every**
curve variant. Fleet-growth correction and smooth seasons do not beat the month-to-month spread. A curve
on `p_max_pu` cannot change timing, and for offshore half of all hours sit at the saturated maximum
(0.8855), so the information is lost before the curve sees it. The weather data still has it: hourly
wind speed at 100 m (`wnd100m`), shear, direction and temperature are in the 2025 cutout.

**Goal:** fit German wind availability on the weather time series itself, one option at a time, each
accepted only if it lowers the *hourly* out-of-sample error. Offshore first, onshore second.

## Coordination with the autonomous task (A0 in `D_auftrag_autonom.md`)

A0.2 changes the offshore turbine in the workflow (option B). M2c solves the same problem from the data,
keeps the neighbours unchanged (D8) and needs no 15-minute rebuild. **The two must not run at the same
time** (both change German offshore availability).
- **In the autonomous task (`D_auftrag_autonom.md`, 2026-12-11): decision (a)**, M2c instead of A0.2;
  extended there by time-series features (S8). If run on its own, the same decision applies.
- *Originally:* group decision needed before the start: (a) M2c instead of A0.2 (recommended; A0.1 onshore
  smoothing stays possible and is then simply the baseline of option S6), or (b) M2c after A0, with the
  A0 profiles as its baseline.
- Precondition check at the start (do not ask, check): `git log` / `git status` show no uncommitted
  changes in `config/`, `workshop/calibration.py`, `workshop/wind_*`; if `config/config.m2-wind.yaml`
  exists, every run uses it (decision b).

## Fixed rules for the whole step

1. **Target:** hourly TSO day-ahead wind forecast, 2025 without September
   (`workshop/interchange/2026-12-11_wind-calibration/forecast_wind_2025_without_september.csv`).
   Per-TSO or per-sea data (S7) only for validation unless stated otherwise.
2. **No curtailment, no scores in any decision.** Curtailment is an output of the market and grid runs,
   which are not calibrated yet (M3–M5). Training-week scores are recorded, not used.
3. **No observed outcome of September 2025.** Every fetch script carries the September guard.
4. **Evaluation protocol (fixed in advance):** leave-one-month-out on the hourly national series
   (11 folds). Metrics per held-out month: RMSE, MAE, |bias|, RMSE in the windiest quarter of hours,
   duration-curve error (mean |sorted model − sorted forecast|), correlation. Reported: mean over months,
   and August + October separately (the neighbours of the test week).
5. **Acceptance rule (per technology, fixed in advance):** an option is accepted if
   (a) mean hourly RMSE drops and the paired monthly differences are significant (mean difference
   > 2 × its standard error over the 11 months), **and**
   (b) windy-hours RMSE is not worse by more than 2 %, **and**
   (c) Aug/Oct RMSE is not worse.
   Else it is rejected and the state stays as before. Never tune a parameter until the rule passes.
6. **Parameters** come from physics or sources (hub height, power-curve shape, air density); free
   parameters are few, monotone and smoothed, as in `fit_wind.py`.
7. Every data file `calibrate()` reads is listed under `backcast: calibration_data` (otherwise the solves
   do not rerun). Changes to German generators only; both variants; every week.
8. Git: only the orchestrator commits (`git add <paths>`, `git pull --rebase` before push). One accepted
   option = one model run (`backcast_all`), diagnostics into its own folder, one score row, one commit.

## Generality first: no fitting to the two training weeks

The calibration has to hold for any week of 2025, above all the unknown test week. Therefore:
- **Sample:** all of 2025 without September (8,040 h). The training weeks are not used to select
  anything; they appear only in the score table and the diagnostics.
- **Out-of-sample protocol** (rule 4) decides every option, never the training scores.
- **Physics before free shape.** Each loss mechanism gets its physical form with at most one or two
  fitted parameters, or a literature value with none. A free-shaped curve is only an alternative that
  must beat the physical chain by the acceptance rule; if both are equal, the physical one stays
  (fewer parameters).
- **Parameter budget:** at most about 10 fitted numbers per technology in the end. Every fitted parameter
  must stay inside a physically plausible range (given in the table); if the fit runs to a bound, the
  option is rejected rather than widened.

## Known causes of the overestimation, and what applies here

Group input 2026-12-11 (summary of known atlite / ERA5 issues), checked against this set-up:

| Cause | Applies here? | Handled in |
|---|---|---|
| Missing cut-out (power curve held at rated above 25 m/s) | **No**: atlite 0.6.1, the configured turbines drop to 0 at 25 m/s with or without `add_cutout_windspeed` (checked 2026-12-11). Storm control of real farms (gradual decline 25–30 m/s) is still missing. | S1d |
| No wake losses (10–20 % and more in dense North Sea clusters, largest at moderate wind) | Yes: PyPSA-Eur uses a flat factor 0.8855, not dependent on wind speed. | S1c, S4 |
| No availability and electrical losses | Partly: inside the flat 0.8855. | S1e (fixed literature values) |
| ERA5 wind speed bias in the 3–25 m/s band; coarse cells smear coast and sea | Possible; direction and size are not known for the German Bight and Baltic, so it is tested, not assumed. | S1b |
| Hub height and shear: profile at 120 m (`NREL_ReferenceTurbine_2020ATB_5.5MW`), real German fleet mostly lower (older farms); static shear offshore ignores stability | Yes (hub height checked 2026-12-11). Stability only if the cutout has a sea-surface temperature (D1 checks). | S1a, S1f |
| Low-wind turbine design (rated at 9.8 m/s; fleet 12–13 m/s) | Yes. | S1a |
| Annual mean capacity (farms commissioned during 2025) | Small (Energy-Charts: 9.22 GW all year, +0.5 GW in December). | not handled |

## Options, tested in this order

Each option starts from the last accepted state. Fits and cross-validation run offline (minutes);
only accepted options go through `backcast_all`.

**S0 – settle the offshore seasons.** Current winter/summer step vs one curve, by the rule (paired
test). Open since the time-series CV; with S1f/S5 the seasons may become unnecessary. 0 parameters.

**S1 – offshore physical chain from wind speed** (replaces `f_off`). Built step by step; each step is
one CV run. Inside the chain a step is kept if it passes the rule **against the previous step of the
chain** (S1a alone has no fitted level and is not expected to beat today's curve). The finished chain
replaces `f_off` only if it passes the rule **against the current state** (balanced curve, S0 result).
The same holds for the onshore chain (S6) against `f_on`.

| Step | Physics | Data | Fitted parameters (plausible range) |
|---|---|---|---|
| S1a | Wind speed per node `v_b(t)`: cell-weighted `wnd100m` (weights `availability_matrix_offwind-ac.nc`), shear to the **fleet hub height** via `wnd_shear_exp`; **fleet power curve** from the capacity-weighted fleet (turbine types, rated speed, specific power from WindGuard / MaStR; nearest atlite turbines, or a generic curve with that specific power) | D1, D2 | 0 |
| S1b | ERA5 wind speed bias: (i) per-cell ratio of the Global Wind Atlas 100 m mean to the ERA5 annual mean (public GWA GeoTIFF), or (ii) one linear factor `v' = α·v` | D1, D2 (GWA) | (i) 0, (ii) α ∈ [0.85, 1.10] |
| S1c | Wakes as a wind-speed deficit that vanishes above rated: `v_eff = v·(1 − d·w(v))`, `w = 1` below rated, falling linearly to 0 between rated and rated + 3 m/s | — | d ∈ [0, 0.20] |
| S1d | Storm control: output falls linearly from 1 at 25 m/s to 0 at 30 m/s (instead of a hard cut-out) | — | 0 |
| S1e | Availability and array-cable losses: fixed factors from literature (e.g. availability 0.95–0.97, electrical 0.97–0.99, middle of the published range) | D2 | 0 |
| S1f | Stability: shear depends on air minus sea-surface temperature (only if D1 finds an SST variable in the cutout; else skipped and noted) | D1 | 1, sign fixed by physics |

| # | Option | What changes | Fitted parameters | Depends on |
|---|---|---|---|---|
| S2 | Free fleet curve (the data-driven alternative) | `g(v)` monotone piecewise-linear on knots 0, 3, 5, 7, 9, 11, 13, 15, 25 m/s, smoothing as in `fit_wind.py`, on the wind speed of S1a(+b). Kept only if it beats the accepted S1 chain by the rule. | ~8 | S1a |
| S3 | Aggregation inside a node | power of each cell then weighted, instead of power of the mean wind; and a 3-hour centred rolling mean of `v` (spatial spread of a farm cluster) | 0 | S1 or S2 accepted |
| S4 | Direction-dependent wakes | wake deficit `d` per wind-direction sector (4 sectors from `wnd_azimuth`), pulled towards the common `d` (penalty; same weight as the curve smoothing, not tuned) | 4, damped, each in [0, 0.25] | S1c accepted |
| S5 | Air density | effective speed `v·(ρ(T)/ρ₀)^{1/3}`, ρ from cutout `temperature` at hub height and the standard atmosphere; may replace month seasons (S0) | 0 | S1 |
| S6 | **Onshore, same chain** | S1a–S1e and S5 for the 595 onshore generators (weights `availability_matrix_onwind.nc`, hub height and specific power of the onshore fleet from MaStR; no storm-control step), then S2 as the alternative. Replaces `f_on`. If A0.1 ran, compare against it. | 0–2 (S2: ~8) | D1, D2 |
| S7 | Regional check (validation only) | per-TSO wind forecast (netztransparenz.de or ENTSO-E with a free token), 2025 without September: 50Hertz offshore = Baltic, TenneT = North Sea; onshore by control area. Error per area for the accepted state. Becomes a fit option (damped per-area parameters) only if one area is off by more than the national error. | 0 (or per area, damped) | D2 |

Expected effect, to be confirmed by the rule: S1a–S1c are the main levers (offshore correlation 0.85 →
higher; windy hours no longer flat at 4–5 GW; level from physics instead of a fitted factor); S3–S5 are
refinements; onshore (S6) has less room (correlation 0.955 already).

## Implementation outline

- New script `fit_ws.py` in a new interchange folder `workshop/interchange/<date>_wind-timeseries/`,
  sharing the CV code of `cv_timeseries.py` (factor it into a small module `cvlib.py` there).
- Output for the model: `workshop/wind_availability_2025.csv.gz` (hourly UTC, one column per German
  generator *bus and carrier* that an accepted option replaces, values = availability `p_max_pu`), plus
  the remaining curves in `workshop/wind_calibration.csv`. `calibrate()` gets a function
  `apply_wind_availability(n)` that overwrites `p_max_pu` of those generators for the week's snapshots
  (all vintages at a bus share the series, as now). Both files listed in `calibration_data`.
- Settings in `workshop/wind_fit.yaml`, new section `timeseries:` (knots in m/s, hub heights, aggregation,
  sectors, air density on/off), so every option is a switch and can be rerun.

## Subagents

The orchestrator (main chat) holds the plan, the acceptance rule, git and `calibrate()`. Subagents get
exactly their part, the fixed rules above and their target folder; they write only there and **never
commit**. At most one subagent reads the 7 GB cutout at a time (memory limit 15 GB); others may run in
parallel.

| Subagent | When | Task | Returns |
|---|---|---|---|
| **D1 weather extraction** | at the start, in parallel with S0 | From `/data/europe/raw/data/cutout/archive/v1.0/europe-2025-sarah3-era5.nc`, chunked by time: per German offshore and onshore node hourly cell-weighted `wnd100m`, `wnd_shear_exp`, `wnd_azimuth`, `temperature` (weights from the availability matrices; also the per-cell series for S3). Report whether a sea-surface temperature exists (`soil temperature` over sea cells?) for S1f. ERA5 annual mean wind per cell for S1b(i). Write compressed files + a short README with checks (no NaN, means plausible against ERA5 climatology). | file paths, checks |
| **D2 fleet and regional data** | at the start, parallel | Capacity-weighted hub height, rated wind speed and specific power (W/m²) of the German offshore fleet (WindGuard report in `../2026-12-11_wind-fit/raw/`, MaStR) and of the onshore fleet (MaStR open data or a published statistic); Global Wind Atlas 100 m mean wind for the German offshore and onshore area (public GeoTIFF); literature values for offshore availability and electrical losses and for wake losses (for the plausible ranges); per-TSO wind forecast 2025 without September (fetch guard). Parameter CSV schema `group, item, quantity, value, low, high, unit, source, retrieved, status`. | CSVs, sources, gaps |
| **Option subagent** (one per option or variant) | S1–S6; S1b variants and S3 variants may run in parallel | Implement the option in `fit_ws.py` behind its switch, run the CV with the fixed protocol, write `cv/<option>_months.csv` and a summary. No decision, no model run. | CV table, figure, one-paragraph reading |
| **Decision subagent** (fresh, not a fork) | only if the acceptance rule is indeterminate (e.g. a metric missing) | Gets candidates, the rule, the CV files; criteria order: AGENTS.md rules, physics/source, out-of-sample error; never scores. | choice + 3–5 sentences, quoted in NOTES.md |
| **Review subagent** (fresh) | after each accepted option, before the commit | Gets `git diff`, the option's NOTES section and these rules, not the orchestrator's view. Checks: September data? scores or curtailment used? all weeks, German generators only, both variants? units, UTC, alignment of hours, `calibration_data` listed? numbers in NOTES match files? | findings with severity; critical ones fixed (one round) |

Sequence:
1. Precondition check; group decision (a)/(b) recorded in NOTES.md.
2. Start D1 and D2 (parallel). Meanwhile S0 (no new data needed): rule → accept or reject → if the state
   changes: run, diagnostics, score row, review, commit.
3. When D1 and D2 are back: S1a → S1b (both variants in parallel) → S1c → S1d → S1e → S1f, each one CV
   through the rule; then S2 as the alternative to the accepted chain. The best accepted offshore
   state: `calibrate()` + data file, run, diagnostics, review, commit.
4. S3 (both variants in parallel), S4, S5, each through the rule; accepted ones: run, review, commit.
5. S6 onshore (same order), then S5 for onshore.
6. S7 with D2's data: validation table per area; fit option only by its condition.
7. Final: one row per accepted option in the score table, M2 NOTES.md points to the new folder,
   `workshop/plan/README.md` status, M7 hand-in note if data files were added, push.

## Outputs

- `workshop/interchange/<date>_wind-timeseries/`: `NOTES.md` (decisions, CV tables per option, accepted
  / rejected with the numbers of the rule), `fit_ws.py`, `cvlib.py`, `cv/`, figures (workshop style):
  hourly CV RMSE per option and month; fleet power curve(s) with data; hourly series of a windy week
  (training weeks and one out-of-sample month, e.g. October) before/after vs forecast.
- `workshop/wind_availability_2025.csv.gz`, `workshop/wind_fit.yaml` (section `timeseries`),
  `workshop/calibration.py`, `config/config.backcast.yaml` (`calibration_data`).

## Done when

- Every option S0–S6 (and each S1 step) has a CV table and a decision by the rule; S7 reported.
- Every fitted parameter is inside its plausible range, and the final parameter count per technology is
  stated (budget about 10).
- Offshore hourly correlation out of sample is reported against 0.85 (and onshore against 0.955); the
  windy hours are no longer capped at one level.
- Each accepted option has its run, diagnostics, score row, review and commit; no September data, no
  curtailment and no scores in any decision.

## Risks and caveats

- The TSO forecast is itself a model (with its own weather input); fitting to it learns its biases.
  The per-area check (S7) and the windy-hours metric are the guard.
- ERA5 at ~30 km smooths local wind; S1b and S3 cover part of it, the rest stays.
- Offshore capacity of the model is the annual mean (9.5 GW); farms commissioned during 2025 (≈0.5 GW in
  December) are not resolved.
- Time: D1 about 20–40 minutes (cutout reading), each option fit + CV a few minutes, each accepted run
  about 2 minutes.
