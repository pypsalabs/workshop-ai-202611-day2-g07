# D4 heat index and D5 plant parameters (macro step AUTO), 2026-12-11

## Question
D4: an hourly heat-demand index for Germany in 2025 (UTC, 0..1) to use as the heat factor in the CHP must-run floor (B6).
D5: CHP share of capacity, minimum load, seasonal availability and biomass full-load hours for each carrier (B5, B6, B7).

## What was done
- `fetch_temperature.sh`: Open-Meteo Historical API (`archive-api.open-meteo.com/v1/archive`), `temperature_2m`, hourly,
  2025-01-01..2025-12-31, `timezone=UTC`. One call per city, 12 calls, retrieved 2026-12-11 → `raw/openmeteo/*.json`.
  This is weather only and contains no market data.
- `build_heat_index.py`: computes the population-weighted mean (weights as set in the task) and daily means per
  **local** day (Europe/Berlin). It smooths them with 1/0.5/0.25/0.125 (normalised), takes `max(0, 15 − T)`, then
  applies the daily shape and the hot-water base, and normalises to max 1. Outputs are `heat_index_2025.csv` (copied to
  `workshop/heat_index_2025.csv`), `heat_index_inputs_hourly.csv` (temperature, raw space heat and index) and
  `heat_index_2025.png/.pdf`.
- `chp_share.py`: reads the BNetzA Kraftwerksliste (`raw/bnetza/`, column `Waermeauskopplung_KWK`) and
  `powerplants.csv` (fallback, for comparison) → `chp_share_by_carrier.csv`.
- `plant_parameters.csv`: all D5 quantities in the parameter schema.

## Result
- The heat index has 8760 values with min 0.130 and max 1.0. Monthly means run from 0.58 in Jan and 0.59 in Feb down
  to 0.13 in Jun–Aug. The winter mean (Oct–Mar) is **0.474** and the summer mean (Apr–Sep) is **0.164**; these are
  the constant values for alternative (2) in B6. The weighted temperature has an annual mean of 11.0 °C, a minimum
  of −7.0 °C and a maximum of 36.3 °C.
- The CHP share (BNetzA flag, 2025 market fleet of units ≥ 10 MW) is lignite 0.94, coal 0.89, CCGT 0.78, OCGT
  0.70, oil 0.33 and biomass 0.85. The fallback `Set == 'CHP'` gives 1.00 / 0.96 / 0.85 / 0.73 / 0.21 / 0.93. Even
  the BNetzA flag only says that heat *can* be extracted, so it is an upper bound on the heat-bound share.
- Minimum load in p.u.: lignite 0.55, coal 0.325, CCGT 0.45 and OCGT 0.45 (Agora 2017 Table 1, "most commonly
  used"); oil 0.30 (DIW DD68 Table 27, range 0.10–0.50); biomass 0.55 (DBFZ Honigsee, 0.50–0.60).
- Seasonal availability: **not_found**. Annual energy availability from VGB 2001–2010 (DIW DD68 Table 29) is given
  for reference: lignite 0.845, coal 0.842, CCGT 0.886, OCGT/oil 0.857, biomass 0.85.
- Biomass full-load hours in 2024 are **4631 h/a**, i.e. p_max_pu 0.529. This is 48,919 GWh gross divided by a mean
  capacity of 10,563 MW (BMWE, EE in Zahlen 2024, Tables 3 and 4).

## Assumptions
1. Daily shape: the mean of BDEW `residential space` and `services space`, weekday or weekend by local day, with each
   column normalised to a daily mean of 1. Reason: district heating from CHP supplies both sectors. The water
   columns of the file are flat (1.0), so they add nothing. Public holidays are treated as weekdays.
2. Local time → UTC: the hour of day and the weekday are taken in Europe/Berlin, which follows DST, and the index is
   stored in UTC.
3. Daily mean per local day. The first local day (1 Jan) lacks the hour 23:00 UTC of 31 Dec 2024, and the last
   UTC hour (31 Dec 23:00 UTC) falls on local 1 Jan 2026, whose daily mean comes from 1 hour. Smoothing at the start
   of the year uses only the days available, with weights renormalised.
4. The hot-water base is 0.15 × the winter peak (Oct–Mar) of the hourly space-heat series and is constant. After
   normalisation it equals 0.130 of the annual maximum.
5. Carrier mapping in the Kraftwerksliste: OCGT = gas turbines without heat recovery boiler + gas engines; CCGT = all
   other natural-gas units, including GT with heat recovery and gas steam turbines, because the model has only CCGT
   and OCGT for gas. Oil = "Mineraloelprodukte" and biomass = "Biomasse"; waste is not included.
6. 2025 fleet in the Kraftwerksliste: commissioned ≤ 2025, decommissioned empty or ≥ 2025, and outside the reserves
   (Netzreserve, Kapazitätsreserve, besonderes netztechnisches Betriebsmittel). Only individual units (MaStR/BNA
   ID) are used; the aggregated rows below 10 MW have no CHP flag. Biomass therefore covers only 1.4 GW of about
   10.6 GW, and the many small biogas CHP units are missing.
7. The current Kraftwerksliste (Datenstand 05.11.2026) was used because older versions cannot be downloaded from the
   same URL. 2025 was reconstructed through the year columns.
8. Minimum load uses the "most commonly used" plants rather than state of the art, because the German fleet is
   mostly older. A range is stored with value = mid. Biomass relies on a single biogas case study.
9. Biomass full-load hours are gross generation over capacity. Both include 50 % waste incineration, so the ratio is
   consistent.

## Gaps
- Seasonal availability (winter/summer) for all six carriers: not_found. Three sources were checked: DIW DD68
  Table 29 (annual only), Agora 2017 (none) and the ENTSO-E Winter/Summer Outlooks (qualitative only). Under B5 the
  value is therefore missing and stays unchanged. Only biomass p_max_pu from full-load hours is available.
- AGEB/Destatis CHP statistics were not retrieved, because BNetzA, the first source in the order, delivered.

## Test week
Only weather (temperature, all of 2025) was fetched. No prices, flows, generation or curtailment were retrieved. The
Kraftwerksliste contains capacities only.

## Files
- `fetch_temperature.sh`, `build_heat_index.py`, `chp_share.py`
- `heat_index_2025.csv` (also `workshop/heat_index_2025.csv`), `heat_index_inputs_hourly.csv`,
  `heat_index_2025.png/.pdf`
- `chp_share_by_carrier.csv`, `plant_parameters.csv`
- `raw/` (git-ignored): openmeteo/*.json, bnetza/Kraftwerksliste_Datenstand_2026-11-05.xlsx, bmwe/, agora/, diw/, dbfz/
