# M1 – Diagnostics of market and grid runs

## Goal
One script that, after every `backcast_all`, shows for each training week (6–12 Jan, 23–29 Jun 2025)
what goes into the model and what comes out, against observed data. Later steps judge their
changes with it. Nothing in the model changes in this step.

## Already there
- Market run (DE+LU one copper-plate zone) and grid run (all line limits): rule `solve_week`,
  `scripts/backcast/solve_week.py`. Results in `results/de-backcast-2025/backcast/weeks/<monday>/solved_{market,grid}.nc`.
- Price and curtailment (grid minus market, all VRE, clipped at 0) and scores: `scripts/backcast/compute_metrics.py`
  → `predictions.csv`, `metrics.csv`, `comparison.png`.
- Input plots of capacity and availability: `workshop/interchange/2026-12-11_inputs/plot_inputs.py`.
- **Observed cross-border exchanges, fetched:** `workshop/interchange/2026-12-11_diagnostics/`
  - `fetch_crossborder.py` (Energy-Charts `/cbpf` physical, `/cbet` commercial; September guard)
  - `crossborder_{physical,commercial}_<monday>.csv`: hourly, UTC, GW, columns Austria, Belgium,
    Czech Republic, Denmark, France, Luxembourg, Netherlands, Norway, Poland, Sweden, Switzerland, sum.
    **Positive = import into DE.** 219 rows incl. lead-in, no NaN.
- **Observed generation per technology, fetched** (also used by M2): `workshop/interchange/2026-12-11_wind-fit/measured_generation_<monday>.csv`
  (hourly, UTC, MW; includes Load, Wind onshore/offshore, Solar, lignite, hard coal, gas, cross border trading ...).

## Facts for writing the script (checked 2026-12-11)
- Snapshots are naive **UTC**, 216 per week (2 lead-in days + 7 days); observed and fetched CSVs are
  naive UTC too. Scored hours: `week_window(week, 2, "Europe/Berlin")` → `(start, score_start, end)`.
- DE generator carriers: CCGT, OCGT, biomass, coal, geothermal, lignite, load shedding, offwind-ac, oil,
  onwind, ror, solar, waste. Storage units: PHS, hydro. VRE marginal cost ~0.01–0.015 EUR/MWh.
- Market run: 100 `copper` links (the merged DE+LU zone, exclude from flows) + 4 `DC` links; 50 lines
  (neighbours and cross-border). Grid run: all lines. Cross-border = branch with bus countries
  {DE or LU} and a neighbour; for the market run treat DE+LU as one side.
- `n.statistics` methods available: energy_balance, supply, curtailment, transmission, prices, ...
- Import of the reused helpers works from the repo root: `from scripts.backcast.compute_metrics import
  curtailment, zone_price` (run with `pixi run python` from `~/pypsa-eur`, not `-I`, since it reads only
  our own networks; the fetch scripts run with `-I`).
- Plot style: `sys.path.insert(0, "workshop/plotstyle"); import studystyle as st; st.use()`.
  Example of a script in this style: `workshop/interchange/2026-12-11_inputs/plot_inputs.py`.

## Tasks
Write `workshop/interchange/2026-12-11_diagnostics/diagnostics.py` (run from repo root with
`pixi run python ...`). Reuse `curtailment()` and `zone_price()` from `scripts/backcast/compute_metrics.py`
and `week_window()` from `scripts/backcast/common.py`; scored hours only. Output per week into
`<monday>/`, PNG 300 dpi and PDF. Observed in ink `#222222`, model blue `#0072B2`, groups via `st.by_group`.

1. **Inputs:** DE load, available onshore/offshore/solar (`p_max_pu·p_nom`), residual load, GW.
   Add measured onshore/offshore output as thin ink lines.
2. **Generation mix:** DE dispatch by technology group, market run and grid run as two panels,
   plus the observed mix (from `measured_generation`) as a third panel.
3. **Curtailment by technology:** onwind, offwind (ac/dc/float), solar; grid minus market, clipped at 0
   per technology. Hourly stacked areas + daily bars vs observed daily total. Note that the per-technology
   sum can differ slightly from the scored total (clipped once over all carriers).
4. **Prices:** hourly model vs observed, price duration curve, negative-price hours.
5. **Import/export per neighbour:** model net import per border = Σ flows of lines/links with one end in
   DE/LU and the other in the neighbour, sign = import into DE. Small multiples; market run vs
   commercial (`cbet`), grid run vs physical (`cbpf`). Weekly net import bar chart.
   NO and SE are observed but not modelled: show them as "not modelled".
   LU is inside the price zone in the market run (zero commercial exchange expected).
6. `diagnostics_<monday>.csv` with all series and `summary.csv` with weekly totals per technology and border.
7. `NOTES.md` per interchange convention; baseline results as the first entry.

## Done when
- Per-technology curtailment totals ≈ `curtailment_model_gwh` of `metrics.csv` (rounding).
- Price series equals `predictions.csv`.
- DE energy balance closes: generation − load − storage ≈ net export.
- Figures checked by eye against BACKCAST.md baseline numbers (curtailment Jan 237 GWh, Jun 736 GWh).
- Committed and pushed (not `raw/`).

## Caveats to state
Observed curtailment is TSO-ordered only (DSO curtailment, ~1/3, missing). Flow comparisons are for
diagnosis; fitting the model to them is overfitting.
