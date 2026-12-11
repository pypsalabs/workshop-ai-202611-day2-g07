# M1 report: what the baseline gets wrong, and where to look

Macro step M1 of the calibration plan (`workshop/plan/M1_diagnostics.md`), 11 December 2026.
Baseline model as handed out, no calibration yet. The training weeks are 6 to 12 January and 23 to 29 June
2025, scored hours only (Monday 00:00 to Sunday 24:00, Berlin time).

## In short

- **Scores:** price MAE 22.2 EUR/MWh (January) and 18.7 (June). Curtailment MAE 20.4 and 72.5 GWh per
  day. In June the model curtails 3.2 times too much, and it has no negative prices against 32 hours
  observed.
- **Too much renewable energy goes in.** Offshore wind is available at twice the measured output in both
  weeks. Solar is 1.5× (June) to 2.6× (January). Onshore wind is 1.3× in January.
- **The wrong thermal plants run.** The model runs hard coal before lignite and almost no gas, while in
  reality lignite runs as baseload and gas 1.3 TWh in the January week. Biomass runs flat out.
- **Germany exports 1.2 TWh too much in January and 0.5 TWh too much in June.** This mirrors the excess
  renewables and the cheap coal.
- **June curtailment comes from all three technologies at once.** Observed curtailment follows the
  wind, with no midday solar peaks.
- **Thermal plants switch fully on or off in the model; in reality they ramp with the price and never
  go to zero** (section 6). `p_min_pu` is 0 for every thermal plant, and there is no unit commitment.
  In June about 8.5 GW of thermal power still ran in hours with prices at or below zero.

Order of the next steps (adapted after this report, see `workshop/plan/README.md`): wind (M2), then
plant costs, availability and must-run (M4), then borders (M5), then renewable bidding (M3), then unit
commitment (M6).

## Scores of the baseline

| | 6 to 12 Jan | 23 to 29 Jun |
|---|---|---|
| Price MAE, EUR/MWh | **22.2** | **18.7** |
| Price mean, model / observed | 93.6 / 90.6 | 59.3 / 63.6 |
| Price correlation (hourly) | 0.83 | 0.90 |
| Negative-price hours, model / observed | 0 / 0 | 0 / 32 |
| Curtailment MAE, GWh per day | **20.4** | **72.5** |
| Curtailment per week, model / observed, GWh | 237 / 322 | 736 / 230 |
| Curtailment correlation (daily) | 0.81 | 0.71 |

Source: `results/.../weeks/<monday>/metrics.csv`, copied to [report/scores.csv](report/scores.csv).

## 1. Inputs: wind and solar available vs measured

![Wind and solar available vs measured](report/inputs_gap.png)

The model has more wind and solar available than was produced, in every technology and both weeks.
Measured output is after curtailment, but TSO curtailment was only 322 and 230 GWh, much less than
the gaps (offshore alone +560 to +590 GWh).

- **Offshore ×2.1 in both weeks.** For days on end the model profile sits flat at ~8.4 of 9.5 GW (see
  the input figures below). This matches the known causes in BACKCAST.md: Baltic placement, a low-wind
  turbine and the flat wake factor. Fix in M2.
- **Onshore ×1.3 in January, ×1.1 in June.** The excess comes in windy hours (peak 56 GW against 44 GW
  measured on 6 January); calm hours are about right. This is the "too peaky" shape. M2.
- **Solar ×2.6 in January, ×1.5 in June.** This was not on the list of known issues. Part of it is
  probably self-consumption of rooftop PV. That energy is in neither the measured public net generation
  nor ENTSO-E load, so it is a modelling question, not only an error. Check it before changing solar.
- **Load matches exactly** (10.0 and 8.6 TWh per week); model and observed both come from ENTSO-E.

## 2. Dispatch: which plants run

![Dispatch model vs observed](report/dispatch_gap.png)

- **Lignite runs too little:** model 0.5 TWh in January and 0 in June, against 1.4 and 0.9 TWh
  observed. **Hard coal runs too much:** 1.9 TWh against 0.8 in January. In the model lignite costs 112
  EUR/MWh and hard coal 89 (baseline notes), so the merit order is reversed. Real lignite plants are
  cheap to run and rarely switch off. Leads: fuel and CO2 cost data, and the must-run and availability
  rules of M4.
- **Gas runs too little:** 0.1 TWh against 1.3 in January. Much of the observed gas output is CHP
  bound to heat demand, which the model does not have (M4).
- **Biomass runs too much:** 1.7 TWh against 0.9 TWh. At 20 EUR/MWh it runs flat out at 9 GW, while
  real plants deliver about 5.5 GW net to the public grid.
- **Exports are too high:** net import −1.6 TWh in January against −0.4 TWh. The excess renewables and
  cheap coal go abroad. Section 4 shows where.

## 3. Curtailment

![Curtailment by technology vs observed](report/curtailment_split.png)

- **January:** the model has too little curtailment (237 against 322 GWh). Day by day the timing is
  right (correlation 0.81), as the daily bars below show.
- **June:** the model has 3.2 times too much curtailment. Offshore wind alone (277 GWh) exceeds
  everything observed. Solar adds 204 GWh in midday peaks of up to 23 GW, while the observed
  curtailment follows the wind and has no solar peaks.
- The 3 GWh between 739 here and the scored 736 GWh is expected. This report clips each technology at
  zero separately, while the scoring rule clips once over all carriers.

Lowering the offshore and solar availability (M2) cuts the June curtailment at its source. Whatever
curtailment remains after that is the grid effect the score is meant to capture.

## 4. Borders: imports and exports

![Net import per border, market run vs commercial](report/border_gap.png)

- **January:** too much export to NL (−572 against −90 GWh), CZ and PL.
- **June:** far too much export to CZ (−619 against −114) and PL (−714 against −44). CH flips to import
  (+406 against −46). FR is +357 against −5.
- **NO and SE** supply about 150 GWh per week of observed import and are not in the model.
- **Group decision (see `workshop/plan/M5_borders.md`):** do not match these flows. Reduce `s_max_pu`
  per border with the published winter and summer NTC values. In the model, the usable capacity to CH
  is 14 GW.

## 5. Prices

The weekly figures below show the price pattern. The model price is a few flat steps set by the
marginal plants (CCGT around 82 to 95 EUR/MWh, then coal and biomass levels), with a floor at 0 to 20
EUR/MWh at midday in June. It misses:

- **Evening peaks of 120 to 250 EUR/MWh.** Without start-up costs and minimum load, there is no scarcity
  premium (M6).
- **Negative prices.** Renewables bid at ~0 and every thermal plant can switch off (M3 for renewable
  bids, M4 for must-run).

## 6. Observed price against observed output: how plants respond to price

![Output by price band, model vs observed](report/price_response.png)

Each technology's mean output per price band. Observed output is grouped by observed price, model
output by model price. Data: [report/price_response.csv](report/price_response.csv).

| June, observed, GW | ≤ 0 (34 h) | 0–50 (19 h) | 50–100 (80 h) | 100–150 (32 h) | > 150 (3 h) |
|---|---|---|---|---|---|
| Lignite | 2.9 | 4.1 | 5.6 | 8.0 | 9.7 |
| Hard coal | 1.1 | 1.5 | 1.8 | 2.9 | 5.1 |
| Gas | 1.2 | 1.4 | 2.1 | 3.1 | 5.4 |
| Biomass incl. waste | 4.2 | 4.4 | 4.7 | 5.1 | 5.3 |
| Net import | −11.1 | −4.2 | +1.8 | +5.1 | +12.0 |

- **In reality every thermal technology rises gradually with the price** (correlation 0.77 to 0.92
  for lignite, hard coal, gas and biomass in both weeks) **and none goes to zero.** At prices at or
  below zero in June, lignite 2.9, hard coal 1.1, gas 1.2 and biomass with waste 4.2 GW still ran.
  That is about 9 GW of must-run, or plants too inflexible to switch off for a few hours: combined
  heat and power, industry, minimum stable load, reserve provision.
- **The model is a staircase of blocks.** Hard coal jumps from 0 to 9 to 15 GW across the bands in
  January. Lignite and gas stay at 0 in June. Biomass sits at 9 to 10.5 GW at any price.
- **Causes found in the network:**
  - `p_min_pu` is 0 for every thermal carrier, with no start-up costs, no minimum up or down times, no
    ramp limits and no committable units. `data/unit_commitment.csv` holds PyPSA-Eur's values (minimum
    load lignite 0.5, nuclear 0.5, CCGT 0.45, coal 0.38, OCGT 0.2), but the baseline doesn't use them.
  - Each node merges all its plants of one carrier into one block with one efficiency. Costs differ
    between nodes (efficiency of hard coal 0.33 to 0.45, CCGT 0.38 to 0.59), but each block is large.
  - Lignite costs 112 EUR/MWh, hard coal 89, although lignite efficiencies are plant-specific (0.33 to
    0.43; values exist for 99 % of lignite capacity, mean 0.356). The gap comes from the cost data:
    CO2 intensity 0.407 t/MWh fuel for lignite against 0.336 for hard coal (at 74 EUR/t the largest
    part), and a fuel price of 7.9 EUR/MWh for lignite against only 7.8 for hard coal.
    *(Corrected 2026-12-11: an earlier version blamed missing lignite efficiencies; the 20 plants
    without a value are units of a few MW.)*
- Caveat: price and output are both driven by demand minus wind and solar; this is correlation, not
  cause. **These observed values show which mechanisms are missing. They must not set floors or slopes**
  (that would fit the model to the training weeks). Values come from literature and plant data (M4, M6).

## Figures per week

All in `<monday>/`, PNG at 300 dpi plus PDF. Hourly data in `<monday>/diagnostics_<monday>.csv`.

### 6 to 12 January 2025

![Inputs January](2025-01-06/inputs.png)
![Generation mix January](2025-01-06/mix.png)
![Curtailment January](2025-01-06/curtailment.png)
![Prices January](2025-01-06/prices.png)
![Borders, market run, January](2025-01-06/borders_market.png)
![Borders, grid run, January](2025-01-06/borders_grid.png)
![Weekly border totals January](2025-01-06/borders_weekly.png)

### 23 to 29 June 2025

![Inputs June](2025-06-23/inputs.png)
![Generation mix June](2025-06-23/mix.png)
![Curtailment June](2025-06-23/curtailment.png)
![Prices June](2025-06-23/prices.png)
![Borders, market run, June](2025-06-23/borders_market.png)
![Borders, grid run, June](2025-06-23/borders_grid.png)
![Weekly border totals June](2025-06-23/borders_weekly.png)

## How the numbers were made

| Quantity | Model | Observed |
|---|---|---|
| Price | `zone_price` of the market run (as scored) | day-ahead DE-LU, `data/backcast/observed/` |
| Curtailment | grid minus market run per technology, clipped at 0 | TSO redispatch "reduce feed-in", same file |
| Wind / solar available | `p_max_pu · p_nom`, DE generators | measured output, Energy-Charts `/public_power` |
| Generation mix | dispatch of DE generators and storage units | public net generation, Energy-Charts |
| Net import per border | flow at the German end of every line or link to the neighbour; market run: DE+LU as one side | `/cbet` commercial, `/cbpf` physical |

**Checks, all passed:** price equals `predictions.csv`. The curtailment sum equals `metrics.csv`
(January exactly; June within the expected clipping difference). The German energy balance closes to
0 MW in both runs, once the losses on lines inside Germany are counted (grid run only, 0.6 to 0.8 GW
on average).

**Reproduce** after any `backcast_all` (about 1 minute):

    pixi run python workshop/interchange/2026-12-11_diagnostics/diagnostics.py
    pixi run python workshop/interchange/2026-12-11_diagnostics/report.py

## Caveats

- Observed curtailment covers only what TSOs ordered. DSO curtailment, about a third of the total, is
  missing, and the model has no distribution grid either.
- The observed mix is *public* net generation and leaves out industrial self-generation. Observed
  generation plus net import is about 0.7 TWh per week below load in January.
- Measured wind and solar output is after curtailment. Do not scale profiles down to it one to one
  (BACKCAST.md); the M2 target is the TSO day-ahead forecast.
- Flows per border are for diagnosis. Fitting line limits to them would fit the model to these two
  weeks.
- None of this uses data of the test week (15 to 21 September 2025).
