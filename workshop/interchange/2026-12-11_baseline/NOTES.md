# Baseline: state before the first calibration run

**Question:** Is the workflow ready to solve the two training weeks, and what goes into the solve?

**Done:** Snakemake dry run of `backcast_all` → "Nothing to be done". The composed network
and the baseline solves of 2025-01-06 and 2025-06-23 are current, so the first change to
`workshop/calibration.py` will only rerun `solve_week` (2 weeks × 2 variants) and `backcast_metrics`.

**Input network:** `resources/de-backcast-2025/networks/backcast_2025.nc` (full year 2025, hourly,
8760 snapshots; `solve_week` cuts out each week plus 2 lead-in days).

- Line limits: `s_max_pu = 0.7` for all lines.
- DE capacities (GW): solar 109.5, onwind 65.9, offwind-ac 9.5, CCGT 29.6, OCGT 5.9,
  coal 15.3, lignite 15.0, biomass 9.0, oil 3.6, waste 3.1, ror 4.0, PHS 7.4.
- DE mean marginal cost (EUR/MWh): lignite 112, coal 89, CCGT 119, OCGT 149, oil 185,
  waste 114, biomass 20, wind/solar 0.

**Baseline scores:** price MAE 22.2 (Jan) / 18.7 (Jun); curtailment daily MAE 20.4 / 72.5 GWh.

**Files:**
- `baseline_metrics_summary.csv`: copy of `results/de-backcast-2025/backcast/metrics_summary.csv`
- `capacities_by_country_carrier_gw.csv`: p_nom by country and carrier, all countries
- `marginal_cost_DE.csv`: mean marginal cost per carrier in DE

Run command: `pixi run snakemake backcast_all -c4 --configfile config/config.backcast.yaml`
