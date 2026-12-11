# Handoff AUTO run – state 2026-12-11, about 14:00 UTC

## Where the model stands (pushed)

`workshop/calibration.py` applies, in this order: M2.1 offshore relocation, M2.3 wind curves,
B1 solar −1000 EUR/MWh in the grid run, B2 running costs from 2025 fuel/CO2 prices of the month
before the week, B2a waste must-run. Scores (price MAE EUR/MWh, curtailment MAE GWh/day):

| State | Jan price | Jun price | Jan curt. | Jun curt. | Validation (3 weeks, daily price MAE) |
|---|---|---|---|---|---|
| Start (M2.3) | 25.6 | 19.6 | 43.8 | 29.8 | 19.7 |
| B1 | 25.6 | 19.6 | 44.1 | 23.1 | – |
| B2 | 25.1 | 20.4 | 42.6 | 23.0 | – |
| B2a | 24.6 | 20.9 | 40.7 | 21.4 | – |

Model still has 0 negative-price hours (June observed 32); the price is too flat.

## In progress (working tree, not committed)

- **B3 cost steps:** `split_cost_steps` in `calibration.py`, switch `B3_VARIANT`, plant list
  `workshop/powerplants_de_b3.csv` (added to `calibration_data` in `config/config.backcast.yaml`).
  Alternative (1) `classes` solved: results in `B3_classes/` (validation 23.0 EUR/MWh over 21 days;
  training Jan 24.3, Jun 20.9). **Next:** set `B3_VARIANT = "units"`, solve training + 3 validation
  weeks, copy to `B3_units/`, run `validate.py compare --step B3 --order B3_classes/val_daily.csv
  B3_units/val_daily.csv --simpler classes`, set the accepted variant, diagnostics, review, commit.
  Note: B3 (classes) made validation worse than B2 would need to be checked – B2/B2a were not solved
  on the validation weeks (0f), so the comparison is only between the two alternatives.

## Open review findings

- B2a (important): waste runs at p_max_pu = 1.0, i.e. 3.1 GW constantly in DE; real output is lower.
  Proposal: utilisation factor from 2024 statistics (no 2025 aggregates: test week). Register A106 to
  be extended.
- B2a: write `B2a_waste/NOTES.md`; README column header "Val. price MAE" → 3 weeks.
- B1 (minor): NOTES wording "grid-caused (grid − market)"; with B8 call `protect_solar_in_grid_run` last.

## Still to do until the test-week hand-in (fixed order)

1. B3 finish (above).
2. **B4 official NTC** per direction (CH 1146/3867 MW, DK 3500 MW, D6); others 0.7 (group G3).
3. **B4b hourly PTDF-based market coupling** (group G3, new): nodal PTDF of the full grid, zonal
   PTDF per hour with GSKs from that hour's renewable feed-in and load per node; method sheet first;
   compared with B4 on the validation weeks (rule 0d). Changes the market run (likely `solve_week.py`).
4. B5 availability (only biomass p_max_pu 0.529; thermal seasonal availability not found).
5. B6 CHP must-run floor, CHP share = lower bound (G6), alternatives index vs seasonal by rule 0d.
6. B7 lignite floor (transitional until M6).
7. B8 renewable marketing: fixed tariff must-take, direct marketing bid ~0 where §51 EEG /
   Solarspitzengesetz remove the premium, else −premium; sink at −500 (G4).
8. B9 redispatch as in the PyPSA example scigrid-redispatch (G8): grid run = market dispatch fixed
   + ramp-up/ramp-down copies, wind/solar ramp-down at C_REDISP 595 EUR/MWh (G5). Needs the market
   result as input of the grid solve (workflow change).
9. Wind adoption: offshore chain S1a–S2 not computed (subagent stopped by budget); onshore S6
   rejected, simplified S6d (smoothed fleet curve, G7) to be specified and tested. If nothing passes:
   offshore one annual curve instead of winter/summer (S0 result).
10. Validation once after B9 and after the wind adoption; closing documents (NOTES, BERICHT.md,
    README status).
11. M7 hand-in: `pixi run snakemake backcast_test -c4 --configfile config/config.backcast.yaml`
    → `workshop/submission/2025-09-15.csv` (uses August fuel prices; needs D1 full-year weather
    only if the wind adoption uses `wind_availability_2025.csv.gz`). M6 unit commitment and M5b
    remain outside this run.

## Group decisions so far

`DECISIONS_GROUP.md` (G1–G8), register `assumptions.csv` (A001–A113).
