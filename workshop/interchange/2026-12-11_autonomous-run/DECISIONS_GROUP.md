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

Register: A105–A112 (to be appended; shell access was blocked by the permission mode when this was written).
