# M2c – wind from the weather time series (options S0–S8)

Method: `METHOD.md` (binding). Data: `data_weather/` (D1), `data_fleet/` (D2). Options write only into
`cv/`. No decision here: the orchestrator applies rule 2.3 to the `rule_a … rule_d` columns.

## README: CV scaffold (interface for option subagents)

Run from the repo root: `pixi run python workshop/interchange/2026-12-11_wind-timeseries/fit_ws.py --option <NAME>`.

- `cvlib.py` – shared code, fixed by METHOD.md 2 and 4:
  - `load_sample()` → `Sample`: network after `relocate_offshore`, 8,040 sample hours (stops on any gap,
    asserts no September), `y(tech)` forecast MW, per tech `gen`, `p_nom`, `pmax` (hours × generators),
    `cap[tech]` = p_nom per (bus, carrier) = weights `P_(b,c)` of METHOD.md 4.
  - `load_weather(tech, var, index)` → D1 series, columns `"<carrier>|<bus>"` (note: D1 uses
    `carrier|bus`, the model file of METHOD.md 8 uses `bus|carrier`). `load_fleet()` → D2 table.
  - `metrics`, `run_cv(model, sample, tech, config)` (11 folds, plus fit `"all"` on the whole sample),
    `summarise`, `paired`, `at_edge`, `edge_rule` (full fit or ≥ 6 of 11 folds), `rule_check` (a)–(d).
  - Model interface: `name`, `fit(train_mask) -> params`, `predict(params, rows_mask) -> MW`,
    `edges(params) -> {param: bool}`; `fit_ws.py` also calls `describe(params) -> flat dict` for the
    parameter table. All parameters of a configuration (also accepted earlier steps) are refitted in
    every fold inside `fit`.
- `fit_ws.py` – models and option builders. New option: model class + `opt_<NAME>(sample, cfg)` returning
  `[(tech, "reference", model), (tech, "candidate", model)]`, register in `OPTIONS`, settings under
  `options.<NAME>` in `ws_settings.yaml`, title in `titles`. `CurveModel` is the current state on
  `p_max_pu` (balanced knots, smoothing 0.03, `lsq_linear` as `fit_wind.solve`, optional step seasons).
- Output per option: `cv/<NAME>_months.csv` (technology × config × month, all METRICS, signed `bias_gw`,
  hours, windy hours), `cv/<NAME>_summary.csv` (means, sd of monthly RMSE, Aug, Oct, Aug/Oct; on the
  candidate row `d_mean_gw`, `d_se_gw`, `windy_ratio`, `rule_a … rule_d`, `all_criteria_met` = pure
  computation), `cv/<NAME>_params.csv` (per fold and `all`, with edge flags), `cv/<NAME>.png/.pdf`.
- `--option REPRO`: control against M2.3 (below).

Hint for S5 (not changed here): D1 `temperature` is in °C (D1 NOTES), METHOD.md 4 table says K.

## Control: reproduction of M2.3 (`cv/REPRO_*.csv`)

Current state (onshore one curve, offshore step), mean over 11 held-out months:

| | RMSE on / off | corr on / off | windy RMSE on / off | Aug/Oct off |
|---|---|---|---|---|
| M2.3 `cv_summary.csv` | 2.364 / 0.913 | 0.955 / 0.849 | 3.407 / 1.097 | 0.960 |
| scaffold, as `cv_timeseries.py` (joint penalty √N over all training hours, annual Q75) | 2.3643 / 0.9128 | 0.9555 / 0.8487 | 3.4066 / 1.0965 | 0.9596 |
| scaffold, METHOD.md definitions (√N per season as `fit_wind.solve`, monthly Q75) | 2.3643 / 0.9129 | 0.9555 / 0.8486 | 3.2670 / 0.9693 | 0.9575 |

Reproduced exactly. The penalty normalisation per season changes offshore RMSE by +0.0001 GW; the monthly
windy quartile lowers windy RMSE (on 3.41 → 3.27, off 1.10 → 0.97 GW), as expected from METHOD.md 2.2.
The full-sample step fit equals `workshop/wind_calibration.csv` (winter 0.5788, summer 0.4694 at 0.8855).

## S0 – offshore: one curve (reference) vs winter/summer step (candidate)

`cv/S0_months.csv`, `cv/S0_summary.csv`, `cv/S0_params.csv`, `cv/S0.png`. Mean over 11 held-out months, GW:

| | RMSE | MAE | abs. bias | windy RMSE | duration | corr | sd RMSE | Aug | Oct | Aug/Oct |
|---|---|---|---|---|---|---|---|---|---|---|
| R one curve | 0.9658 | 0.7559 | 0.3171 | 1.0347 | 0.3646 | 0.8501 | 0.1221 | 0.9674 | 0.9397 | 0.9535 |
| K step | 0.9129 | 0.7062 | 0.2192 | 0.9693 | 0.3243 | 0.8486 | 0.1289 | 0.9610 | 0.9540 | 0.9575 |

Paired K − R (mean, SE over 11 months): RMSE −0.0529 (0.0254), windy RMSE −0.0654 (0.0634), MAE −0.0497
(0.0217), |bias| −0.0979 (0.0644), duration −0.0403 (0.0507), corr −0.0016 (0.0007).
Rule computation: (a) yes (0.0529 > 2 × 0.0254 = 0.0508, narrow), (b) yes (ratio 0.937), (c) **no**
(0.9575 > 0.9535), (d) yes (sum of rises 0.47–0.60 in all fits, never near 0 or 1).

Reading: the step lowers the hourly error in 8 of 11 months, mostly in summer and early winter where the
one curve is off in level (June −0.17, July −0.12, December −0.16 GW), but January (+0.11), March (+0.009) and October
(+0.014) get worse, so the gain is only just beyond two standard errors and the Aug/Oct mean is 0.004 GW
higher. The step changes the level, not the timing: correlation is unchanged (0.849 vs 0.850). Under the
new monthly windy quartile the step is better in the windy hours (0.97 vs 1.03 GW); under the old annual
quartile it was worse (1.10 vs 1.02), so the M2.3 "windy hours worse" finding came from the definition,
not from the step. Criterion (c) is not met on the unrounded values; the decision is the orchestrator's.

## S6 – onshore chain S6a → S6b → S6c (= S1a–S1c onshore)

Code `fit_ws_onshore.py` (own file; offshore chain runs in `fit_ws.py`), settings `ws_settings_onshore.yaml`,
`cvlib.py` unchanged. Reference f_on = `CurveModel` one curve (same code as S0/REPRO, 2.3643 GW reproduced).
Files: `cv/S6a_*`, `cv/S6b_*`, `cv/S6c_*`, `cv/S6chain_*` (`_months/_summary/_params.csv`), `cv/S6a_offset.csv`,
`cv/S6.png/.pdf`. Run: `pixi run python workshop/interchange/2026-12-11_wind-timeseries/fit_ws_onshore.py`
(about 4 min; `--plot-only` redraws the figure from the CSVs).

**Inputs.** D2 onshore hub height and specific power `not_found` → **substitute (W08, "Ersatz")**: model
turbine Vestas V112, h = 80 m, SP = 312 W/m² → v_r,fleet = 10.0 · (312/228.7)^(1/3) = 11.09 m/s on the stretched
NREL 5.5 MW shape, hard cut-out 25 m/s. (The atlite V112 file peaks at 3.06 MW, i.e. 310.6 W/m²; METHOD.md
fixes 312 → v_r differs by 0.05 %, irrelevant.) D1: 100 onshore buses, all with p_nom (65.9 GW), none missing.
Capacity-weighted mean v_hub 5.02 m/s. S1e onshore not run: METHOD.md S6 makes it optional and S1e needs both
availability and electrical efficiency from D2; D2 has only onshore availability (0.97, UBA) → "ausgelassen
(Daten)". S2 onshore is optional at the very end of METHOD.md 3 ("nur wenn danach Zeit bleibt") → not run here.

Offset check (S6a, full sample, reported only): corr −1 h 0.9426, **0 h 0.9451**, +1 h 0.9387 → maximum at 0.

| step (cand vs ref) | RMSE K / R | d̄ (SE) | windy K / R (ratio) | Aug/Oct K / R | corr K / R | params (full fit; folds) | (a) (b) (c) (d) |
|---|---|---|---|---|---|---|---|
| S6a vs f_on (info only) | 3.8729 / 2.3643 | +1.5086 (0.2605) | 5.624 / 3.267 (1.72) | 4.727 / 2.140 | 0.9459 / 0.9555 | none | F F F T |
| S6b vs S6a | 3.8721 / 3.8729 | −0.0008 (0.1465) | 5.822 / 5.624 (1.035) | 5.053 / 4.727 | 0.9471 / 0.9459 | α = 1.0200 (1.011–1.036), interior | F F F T |
| S6c vs S6a (S6b not kept → α = 1, d only) | 3.8729 / 3.8729 | 0.0000 (0.0000) | 5.624 / 5.624 (1.000) | 4.727 / 4.727 | 0.9459 / 0.9459 | d = 0.0000 in all 12 fits (lower bound) | F T T F |
| chain = S6a vs f_on | 3.8729 / 2.3643 | +1.5086 (0.2605) | 5.624 / 3.267 (1.72) | 4.727 / 2.140 | 0.9459 / 0.9555 | none | F F F T |

Mechanical chaining by rule_check: S6b fails (a)–(c) → not kept; S6c built on S6a fails (a) and (d) → not
kept; the finished chain is S6a alone and fails (a)–(c) against f_on. Decision: orchestrator.

Reading: the physical onshore chain from node-mean ERA5 wind is far worse than the curve on p_max_pu
(+1.51 GW hourly RMSE, worse in all 11 months, correlation 0.946 vs 0.955). The pattern is the known "too
peaky" onshore problem in stronger form: the fleet curve undershoots in most months (bias −1.6 to −3.8 GW
Feb–Aug, Nov, Dec) and overshoots in the windy hours of stormy months (windy RMSE Oct 11.1, Jan 7.7 GW). A
speed factor α cannot fix both at once (fit 1.02, raises the level and worsens Jan/Oct); the wake deficit can
only lower output at moderate wind, where the chain is already too low, so d goes to 0 in every fold. Likely
causes, not tested (would be new options, not tuning): node means of wnd100m and shear smooth away the spatial
spread of a 65.9 GW fleet (a steep single-turbine curve on a mean speed), the substitute 80 m/312 W/m² turbine is
not the fleet, and ERA5 is slow over complex terrain in the south (D1). The curve on p_max_pu keeps the atlite
cell-level aggregation and remains the better onshore representation in this test.

## S1 – offshore chain S1a → S1b(ii) → S1c → S1d → S1e, then S2

Code `fit_ws_offshore.py` (own file, prefix `off_`/`Off`; imports `cvlib` and `fit_ws.CurveModel`), settings
`ws_settings_offshore.yaml` (rest of the aborted attempt, checked against METHOD.md and kept; plot/S2 notes added).
Run: `pixi run python workshop/interchange/2026-12-11_wind-timeseries/fit_ws_offshore.py` (about 20 s).
Files: `cv/S1a_*`, `cv/S1b_*`, `cv/S1c_*`, `cv/S1d_*`, `cv/S1e_*`, `cv/S1chain_*`, `cv/S2_*`, `cv/S2info_*`
(`_months/_summary/_params.csv`), `cv/S1a_offset.csv`, `cv/S1a_offset_diagnosis.csv` (`off_lag_diagnosis.py`),
`cv/S1.png/.pdf` (monthly CV RMSE), `cv/S1_curves.png/.pdf` (fleet curves with data). Reference f_off = one
curve on p_max_pu (S0 reference, 0.9658 GW reproduced).

**Inputs.** D1 offshore files without September; 10 (bus, carrier) with p_nom > 0, all `offwind-ac`, 9.5 GW
(none missing in D1). D2: h = 96 m, SP = 378 W/m² (both per-turbine fleet means, status ok; capacity-weighted
values not_found) → SP_ref 228.66 W/m², v_r,fleet = 10.0·(378/228.66)^(1/3) = **11.82 m/s** (D2 derived generic
v_r 11.91 m/s reported only; sourced v_r not_found). S1e: η_avail 0.9265 (midpoint, status range) × η_el 0.965
= 0.8941. Wake 0.868 reported only. Capacity-weighted mean v_hub 7.70 m/s.

**Offset check (S1a, full sample):** corr −1 h **0.8424**, 0 h 0.8383, +1 h 0.8284 → **maximum not at 0**.
METHOD.md 1 calls this an alignment error ("Methode anhalten, Ursache klären, Register"). Diagnosis (reported
only): the model's own offshore p_max_pu (f_off, atlite on the same ERA5 time stamps) shows the same
(−1 h 0.8711, 0 h 0.8651), as does S2; winter and summer alike; onshore (S6a) peaks at 0. So it is not a D1 or
join error of this chain but a timing offset between ERA5/model offshore and the TSO offshore forecast. Nothing
was shifted; results below are with the fixed alignment of METHOD.md. Decision on halting/clarifying: orchestrator.

| step (cand vs ref) | RMSE K / R | d̄ (SE) | windy K / R (ratio) | Aug / Oct K | Aug/Oct K / R | corr K / R | params (full fit; folds) | (a)(b)(c)(d) |
|---|---|---|---|---|---|---|---|---|
| S1a vs f_off (info) | 1.7274 / 0.9658 | +0.7616 (0.1447) | 2.292 / 1.035 (2.215) | 1.253 / 2.551 | 1.902 / 0.954 | 0.8237 / 0.8501 | none | F F F T |
| S1b vs S1a | 1.4888 / 1.7274 | −0.2387 (0.0504) | 1.830 / 2.292 (0.798) | 1.182 / 2.259 | 1.720 / 1.902 | 0.7811 / 0.8237 | α = 0.8769 (0.867–0.887) | T T T T |
| S1c vs S1b | 1.4888 / 1.4888 | −0.0000 (0.0000) | 1.830 / 1.830 (1.000) | 1.182 / 2.259 | 1.720 / 1.720 | 0.7811 / 0.7811 | α 0.8769, d = 0.0001 (0–0.0007, lower bound in 12/12) | F T T F |
| S1d vs S1b | 1.4888 / 1.4888 | −0.0000 (0.0000) | 1.830 / 1.830 (1.000) | 1.182 / 2.259 | 1.720 / 1.720 | 0.7811 / 0.7811 | α 0.8769 (no hour with α·v_hub ≥ 25 m/s; max v_hub 24.96) | F T F* T |
| S1e vs S1b | 1.3665 / 1.4888 | −0.1223 (0.0297) | 1.658 / 1.830 (0.906) | 1.115 / 1.963 | 1.539 / 1.720 | 0.8030 / 0.7811 | α = 0.9377 (0.928–0.946) | T T T T |
| chain S1a-S1b-S1e vs f_off | 1.3665 / 0.9658 | +0.4007 (0.1023) | 1.658 / 1.035 (1.602) | 1.115 / 1.963 | 1.539 / 0.954 | 0.8030 / 0.8501 | α = 0.9377 (1 fitted) | F F F T |
| S2 vs f_off (reference by 2.4.4) | 0.9637 / 0.9658 | −0.0021 (0.0060) | 1.029 / 1.035 (0.994) | 0.934 / 0.942 | 0.938 / 0.954 | 0.8503 / 0.8501 | 8 rises, g(25) = 0.568 (0.556–0.581), sum not binding | F T T T |
| S2 vs chain (info) | 0.9637 / 1.3665 | −0.4028 (0.0987) | 1.029 / 1.658 (0.621) | – | 0.938 / 1.539 | 0.8503 / 0.8030 | – | T T T T |

\* S1d: identical predictions up to the refit of α at optimiser precision (no storm hour exists); (c) is False
only by a difference far below the 5th decimal (unrounded comparison, METHOD.md 2.3). Not relevant: (a) fails.

Mechanical chaining (cvlib.rule_check, computation only): S1b passes → kept; S1c fails (a), (d) → dropped;
S1d fails (a), (c) → dropped; S1e (on S1b) passes → kept. Finished chain S1a-S1b-S1e (1 fitted number, α) fails
(a)–(c) against f_off. S2 is checked against f_off and fails (a). By the rule nothing replaces f_off; next per
METHOD.md 2.4.5 would be S5, S8.1, … as further chain steps on S1a-S1b-S1e (not run here). Decision: orchestrator.

Reading: the physical chain improves step by step (S1b and S1e each clearly significant), but stays 0.40 GW
worse than the curve on p_max_pu, and its hourly correlation (0.80) is below f_off (0.85). The fleet curve
reaches 0.89 p.u. at rated wind, while the TSO forecast saturates near 0.55–0.57 of 9.5 GW above ~11 m/s (bin
means even fall slightly above 13 m/s); α < 1 (0.88 without losses) only lowers the speed, not the ceiling, so
the chain overshoots strongly in windy months (Jan, Oct) and undershoots at moderate wind. The wake deficit
cannot help, because it acts only below rated and lowers output there, where the chain is already too low
(d → 0 in every fold). The storm ramp never acts (node-mean ERA5 at 96 m stays below 25 m/s). S2, which can set
the ceiling freely, ends at g(25) = 0.57 and is practically the same as f_off (−0.002 ± 0.006 GW): with node
means, the speed input carries no more timing information than atlite's p_max_pu. The low ceiling (≈ 5.4 GW of
9.5 GW) is a level issue of the target or the capacity (e.g. 9.5 GW annual mean vs. farms not yet feeding in,
grid-connection limits, forecast conventions) that no physically bounded chain parameter covers; finding its
cause would be a new option, not tuning.
