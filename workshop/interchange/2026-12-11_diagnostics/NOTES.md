# Diagnostics of market and grid runs (macro step M1, `workshop/plan/M1_diagnostics.md`)

**Full report with all figures: [REPORT.md](REPORT.md)** (overview charts made by `report.py` into `report/`).

**Question:** How do inputs, generation mix, curtailment by technology, prices and cross-border
exchanges of the market and grid runs compare with observed data in the training weeks?

**How to run** (after every `backcast_all`, from the repo root, about 1 minute):

    pixi run python workshop/interchange/2026-12-11_diagnostics/diagnostics.py

It reads only our solved networks and the CSVs already fetched; no downloads. Scored hours only.
It prints four checks per week. The observed exchanges come from `fetch_crossborder.py`
(`pixi run python -I ...`, Energy-Charts `/cbpf` physical and `/cbet` commercial, guard against
September, raw JSON in `raw/`, not committed). Positive = import into DE.

**Per week, in `<monday>/`** (PNG 300 dpi + PDF):

| File | Content |
|---|---|
| `inputs` | load and residual load (model vs observed); onshore, offshore and solar available (`p_max_pu·p_nom`) vs measured output |
| `mix` | DE dispatch by group: market run, grid run, observed (public net generation); net import, storage, grid losses |
| `curtailment` | grid minus market per technology (clipped per technology), hourly and daily vs observed TSO total |
| `prices` | hourly model vs observed, duration curve, negative-price hours |
| `borders_market`, `borders_grid` | net import per neighbour: market run vs commercial, grid run vs physical |
| `borders_weekly` | weekly net import per border, all four sources |
| `diagnostics_<monday>.csv` | every hourly series behind the figures, MW and EUR/MWh |

`summary.csv`: weekly totals in GWh (columns `week, quantity, item, source, gwh`).

**Checks (baseline, all passed):**
- Curtailment per technology summed: Jan 237.3 GWh = `metrics.csv` 237.3; Jun 739.3 vs 735.9. The
  difference is expected: clipped at 0 per technology here, once over all carriers in the score.
- Price equals `predictions.csv` (max difference 0.000).
- DE energy balance closes to 0.000 MW in both runs. The grid run has transmission losses (PyPSA-Eur
  default); lines inside DE lose 0.6 to 0.8 GW on average, and the mix shows them as "Grid losses".
  Imports are measured at the German end, so losses on cross-border lines fall on the neighbour.

**Baseline results (GWh per scored week; model = market run unless stated):**

| | Jan model | Jan observed | Jun model | Jun observed |
|---|---|---|---|---|
| Onshore available / measured | 4962 | 3934 | 3001 | 2771 |
| Offshore available / measured | 1077 | 518 | 1130 | 539 |
| Solar available / measured | 746 | 292 | 3358 | 2224 |
| Lignite | 504 | 1405 | 0 | 912 |
| Hard coal | 1908 | 794 | 411 | 318 |
| Gas | 92 | 1335 | 0 | 350 |
| Biomass + waste | 1659 | 917 | 1298 | 778 |
| Net import (all borders; obs. commercial) | −1611 | −393 | −603 | −112 |
| Grid curtailment: onshore / offshore / solar | 124 / 102 / 11 | 322 (total) | 258 / 277 / 204 | 230 (total) |

What this shows, for the later steps:
1. **Wind and solar are too high going in** (M2). Offshore about 2× measured in both weeks.
   Onshore +26 % in January. Solar is +51 % in June and 2.5× in January. Measured output is after
   curtailment, but curtailment explains only a few hundred GWh. Part of the solar gap is probably
   self-consumption, which is in neither the public net generation nor ENTSO-E load. To be checked
   before changing solar.
2. **Thermal merit order is wrong.** The model runs hard coal before lignite (mean marginal cost
   lignite 112, coal 89 EUR/MWh, see `2026-12-11_baseline`). Lignite in reality runs as baseload
   (Jan 1.4 TWh, Jun 0.9 TWh), and gas runs 1.3 TWh in January (CHP heat demand). This leads into
   M4 (must-run, availability) and the fuel prices in the cost data.
3. **Biomass runs flat at 9 GW** (marginal cost 20) against about 5 to 5.5 GW observed.
4. **Germany exports far too much** (Jan −1.6 TWh vs −0.4, Jun −0.6 vs −0.1). This is the mirror
   image of too much renewable and too little thermal in neighbours. The biggest gaps are NL
   (Jan −572 vs −90), CZ and PL (Jun −619 / −714 vs −114 / −44), and CH flips sign in June. NO and
   SE (about +80 and +70 GWh per week of import) are not modelled. Relevant to M5.
5. **June curtailment is spread over all three technologies.** Offshore 277, onshore 258, solar 204
   GWh. The observed curtailment follows the wind and has no solar peaks. Offshore curtailment drops
   once the offshore profile is fixed (M2).
6. Prices: no negative hours in the model (observed 0 in Jan, 32 in Jun). Midday floor at about
   0 to 20 EUR/MWh, evening peaks capped at about 95 EUR/MWh.

**Caveats:**
- Observed curtailment is TSO-ordered only. DSO curtailment, about a third of the total, is missing.
- The observed mix is *public* net generation. It leaves out industrial self-generation, so
  observed generation + net import is about 0.7 TWh per week below load in January.
- Comparing flows per border is for diagnosis. Tuning line limits until these flows match would fit
  the model to the training weeks (overfitting).
- The Luxembourg panel of the market run shows the copper-link flow inside the price zone. The
  observed commercial DE–LU exchange is not zero, so it is not directly comparable.

**Report as one file** (all figures and fonts embedded, ~7 MB, opens in any browser, print to PDF from
there; not committed, rebuild after `report.py`):

    cd workshop/interchange/2026-12-11_diagnostics && pandoc REPORT.md -f gfm -t html5 --standalone \
      --embed-resources --css report/report.css --resource-path=. \
      --metadata pagetitle="M1 report" -o REPORT.html
