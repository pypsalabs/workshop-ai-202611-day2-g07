# M4.1 – Running costs of the thermal plants (reduced first part of M4)

Run order: next model change after M2 (README). Can start as soon as the M2 follow-up is committed.
Changes only `marginal_cost` in `calibrate()`; no must-run, no availability (later parts of M4).

## Goal
The baseline ranks the plants wrongly: lignite costs 112 EUR/MWh, hard coal 89, CCGT 119 (DE means), so
coal runs first, lignite never runs in June (model price ≤ 96 EUR/MWh), gas hardly runs. Replace the
2025 cost assumptions of the cost database by published 2025 values, and give each node a cost spread
instead of one block per carrier. Must hold for any week of 2025.

## Facts (checked 2026-12-11)
- Marginal cost is static (`n.generators.marginal_cost`, no time series), built as
  `fuel / efficiency + VOM + CO2 price × CO2 intensity / efficiency`.
- Cost data `resources/de-backcast-2025/costs_2025_processed.csv` (EUR/MWh fuel, t/MWh fuel):

  | Carrier | fuel | CO2 intensity | VOM (EUR/MWh_el) | default efficiency |
  |---|---|---|---|---|
  | lignite | 7.94 | 0.407 | 4.10 | 0.33 |
  | coal | 7.82 | 0.336 | 4.10 | 0.356 |
  | gas (CCGT/OCGT) | 42.90 | 0.198 | 5.74 / 6.01 | 0.57 / 0.405 |
  | oil | 43.00 | 0.257 | 8.01 | 0.35 |
  | biomass | 9.35 | 0 | 0 | 0.468 |

  CO2 price 74 EUR/t (`costs: emission_prices: co2` in `config/config.backcast.yaml`).
- DE generators: one per node and carrier; mean efficiency lignite 0.356 (17), coal 0.387 (29), CCGT
  0.521 (96), OCGT 0.403 (100). Efficiencies are plant-specific for 99 % of lignite capacity, 68 % of hard
  coal, 54 % of gas (`resources/de-backcast-2025/powerplants.csv`, column `bus` gives the node).
- The plant list holds **sites**, not blocks: e.g. Neurath 4,211 MW with one efficiency 0.338, although
  its newest blocks reach ~0.43. Lignite ≥ 50 MW: 13 sites on 7 nodes; hard coal 30 units on 21 nodes;
  gas 131 units on 59 nodes (up to 13 per node).
- M1 report §6 (context, not a target): observed output rises gradually with price; model in blocks.

## Tasks
1. **Sources first** (`workshop/interchange/<date>_plant-costs/`, NOTES.md with every number and its
   source, all published before the auction, allowed for any week):
   - CO2: EUA price 2025 (annual or monthly mean; exchange or statistics office data).
   - Gas: TTF 2025 (monthly, e.g. World Bank commodity table already in `data/`, used by
     `conventional: dynamic_fuel_price`), plus a transport/structuring adder if a source gives one.
   - Hard coal: API2 2025 (monthly), converted to EUR/MWh_th.
   - Lignite: variable fuel cost of the mines (no market price; literature/studies of the German
     power market, state the range and pick the central value before looking at any score).
   - Optional: block-level efficiencies from the BNetzA Kraftwerksliste (allowed: installed data) to
     split sites like Neurath.
   Decide: monthly prices (`dynamic_fuel_price: true`, ~3 min rebuild, workflow-wide) or constants set
   in `calibrate()` (seconds). Recommendation: constants per month in `calibrate()` chosen by the week's
   date, so the test week uses September prices without a rebuild.
2. **Change 1 – prices:** recompute `marginal_cost` of German (and, for consistency, neighbour) thermal
   generators from the sourced fuel and CO2 prices with each generator's own efficiency. Run
   `backcast_all`, diagnostics into the step's own folder
   (`diagnostics.py <folder>`, `report.py <folder>`), score row, commit.
3. **Change 2 – cost spread:** split each German lignite, coal, CCGT generator into the units/blocks at
   its node (from the plant list, or 2–3 efficiency classes where a node has many units); same total
   `p_nom`, `p_max_pu` copied, own efficiency and `marginal_cost`. Generators of a carrier at a node must
   keep their sum; check the fleet totals against `fleet_comparison.csv`. Run, score row, commit.
4. Check in the price-response figure (M1 report §6 style): supply rises in more, smaller steps; lignite
   runs at least in the expensive June hours.

## Done when
Every cost number has a source in NOTES.md; merit order lignite vs coal vs gas follows the sourced
prices; two score rows; committed and pushed.

## Caveats
Do not sweep prices or efficiencies against the training scores. Lignite still switches off at low
prices after this step; the floor comes in M4.2/M4.3 (must-run) and M6.
