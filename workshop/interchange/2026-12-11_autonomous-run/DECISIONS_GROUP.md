# Group decisions during the AUTO run (2026-12-11, after the first interruption)

| # | Question | Decision of the group | Implementation |
|---|---|---|---|
| G1 | October weeks need the September fuel prices (excluded) | No October weeks are needed; the test is in September | Validation week 2025-10-20 dropped: 3 validation weeks, 21 days; rule otherwise unchanged. October weeks raise an error in `set_running_costs` (no silent fallback). |
| G2 | CO2 cost of waste incineration | Waste incineration is must-run | All `waste` generators: `p_min_pu = p_max_pu` in both runs (own step B2a); its marginal cost no longer sets the dispatch. |
| G3 | Borders | Official NTC first; second option hourly PTDF-based (flow-based) market coupling, starting from the high-resolution nodal PTDF and aggregating with zonal GSKs from the hourly renewable feed-in and load series | B4: published NTC per direction (CH, DK) as a net-exchange limit per border; borders without a published NTC keep 0.7. Then B4b: flow-based market run (M5b), compared with B4 on the validation weeks by rule 0d. |
| G4 | Bidding floor of renewables (B8) | A proposal that fits reality | Fixed-tariff share must-take; direct marketing bids at about 0 where §51 EEG / Solarspitzengesetz remove the premium at negative prices, otherwise at −premium. Observations of the test week are not used (AGENTS.md). |
| G5 | C_REDISP = 595 EUR/MWh | Fits, corresponds to Redispatch 2.0 | B9 as planned. |
| G6 | CHP share for the must-run floor (B6) | Use the lower bound | `KWK_c` = column `low` of plant_parameters.csv. |
| G7 | Onshore wind after the S6 rejection | Simplified new option | S6d: smoothed fleet power curve (spatial spread); method sheet addendum first. |
| G8 | How to model redispatch (B9) | Use the PyPSA example "scigrid-redispatch" (https://docs.pypsa.org/latest/examples/scigrid-redispatch/) | Grid run as a redispatch of the market result: market dispatch per generator fixed (`p_min_pu = p_max_pu = p_market / p_nom`), plus a "ramp up" copy (`p_max_pu` = unused availability) and a "ramp down" copy (`p_min_pu = −p_market / p_nom`, `p_max_pu = 0`); costs per Redispatch 2.0: ramp-down of wind/solar at −C_REDISP-equivalent priority (minimum factor 10), conventional ramp-down compensated, ramp-up at marginal cost. Needs the market solve as input of the grid solve (change in `rules/backcast.smk` / `solve_week.py`, shared workflow) – method sheet first, at B9. |

Register: A105–A113 (to be appended; shell access was blocked by the permission mode when this was written).
