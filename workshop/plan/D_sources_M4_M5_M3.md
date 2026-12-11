# D – Collect the published inputs for M4, M5 and M3 (no model change, can start now)

Can run **in parallel** with the model steps, best by the second group member in their own workspace:
it only fetches and documents data, never changes `workshop/calibration.py`, configs or rules, and
writes only into its own interchange folders. Three independent parts; each can be its own chat. Every
part ends with NOTES.md, the CSV that the later model step reads, and a commit (`git pull --rebase`).

Rules for all parts: only data published before the day-ahead auction or physical/statistical data
(weather, capacities, published limits, tariff rules). **Nothing observed of 15–21 September 2025**
(prices, flows, generation, curtailment, aggregates including those days). Raw downloads into `raw/`
(git-ignored), parse with `pixi run python -I`. Values are not chosen by looking at the training scores.

## D4 – Heat demand, CHP and availability (for M4.2 / M4.3)
Folder `workshop/interchange/<date>_heat-demand/`. Details of method in `M4_availability_mustrun.md` (4b).
1. Hourly 2-m temperature 2025 for ~10 large German cities (DWD Climate Data Center open data, or
   Open-Meteo historical API), population weights. Weather of the whole year is allowed.
2. Heat index `workshop/heat_index_2025.csv` (hourly UTC, 0..1): heating degree hours below 15 °C,
   smoothed over previous days, daily shape from `data/heat_load_profile_BDEW.csv`, a hot-water base.
3. CHP capacity per carrier in Germany from a source better than the `Set == 'CHP'` flag of
   `powerplants.csv` (the flag marks 100 % of lignite and 96 % of hard coal as CHP, which overstates
   the heat-bound part): e.g. BNetzA Kraftwerksliste (column on heat extraction), statistics of
   Destatis/AGEB on CHP generation. Result: `chp_share_by_carrier.csv` with source.
4. Minimum stable load per carrier from literature (also for the transitional lignite floor 4d) and
   seasonal availability factors (planned maintenance) per carrier; biomass full-load hours from annual
   statistics (2024, or 2025 without September). Result: `plant_parameters.csv` (value, unit, source).

## D5 – Seasonal transfer capacities per border (for M5)
Folder `workshop/interchange/<date>_ntc/`. Group decision: seasonal published NTC per border sets
`s_max_pu` of the cross-border lines, published values take precedence.
1. For each German border (AT, BE, CH, CZ, DK, FR, LU, NL, PL) find published **winter and summer**
   2024/25 and 2025 transfer capacities, both directions: TSO publications, ENTSO-E (if accessible without
   a key), JAO (flow-based max net positions for the CWE/Core borders; state how a seasonal value is
   derived, e.g. median of the allowed months).
2. State which months count as winter and summer in each source, and which season the test week
   (15–21 September) falls in.
3. Result `ntc_seasonal.csv` (`border, direction, season, mw, source`) and, for reference, the model's
   usable capacity per border (CH 14.0, NL 9.5, AT 7.0, DK 5.6, PL 4.9, CZ 4.8, FR 4.4, LU 2.8, BE 1.0
   GW; `M5_borders.md`) with the implied `s_max_pu` per border and season. Flag borders where the
   factor is far below 0.7 (likely CH) for the group.

## D3 – How renewables are marketed (for M3a)
Folder `workshop/interchange/<date>_res-marketing/`.
1. Capacity in fixed feed-in tariff vs direct marketing per technology (onshore, offshore, solar;
   Netztransparenz EEG data, BNetzA, Marktstammdatenregister statistics), for 2025.
2. Typical market premiums 2025 per technology (anzulegender Wert minus market value; Netztransparenz
   publishes monthly market values, use months other than September or the annual figure without
   September) and the rule changes of 2025 (Solarspitzengesetz: no payment at negative prices for new
   plants; §51 EEG).
3. Redispatch 2.0 cost rule: BNetzA minimum factor (10 for renewables, 5 for CHP) and a typical
   conventional redispatch cost to turn it into EUR/MWh.
4. Result `res_marketing.csv` (`technology, quantity, value, unit, source`).

## Done when
Each part has NOTES.md (question, what was done, result, files), a CSV with a source per number, and is
committed and pushed. The model steps (M4.2/4.3, M5, M3a) then only read these files.
