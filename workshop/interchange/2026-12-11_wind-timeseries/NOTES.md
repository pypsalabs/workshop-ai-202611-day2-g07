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
