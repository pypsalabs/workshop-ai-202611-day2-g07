# M4 – Plant unavailability and heat-dependent must-run floors

## Goal
Thermal plants are always fully available and never forced to run in the baseline. In reality
planned and forced outages remove capacity (higher prices, more imports), and combined heat and power
plants must run when heat is needed (more surplus, negative prices, curtailment in winter).

## 4a – Unavailable plants
- **Preferred: announced unavailability** (REMIT urgent market messages / non-usability): known before
  the auction, therefore allowed for any week including the test week. Sources without an ENTSO-E key:
  EEX Transparency platform (non-usability of German units), the TSOs' publications. Map units to model
  generators by node and carrier (`resources/de-backcast-2025/powerplants.csv` holds the matched units)
  and reduce `p_max_pu` for the hours of the outage.
- **Fallback: availability factors** per carrier and season from literature (e.g. planned maintenance
  concentrated in summer: lignite/coal ~0.85 summer, ~0.92 winter; CCGT similar), applied as constant
  `p_max_pu` in `calibrate()` for any week. Nuclear in FR/BE/CH already uses 2024 availability
  (`data/nuclear_p_max_pu.csv`).
- Neighbours: at least FR nuclear and PL coal; same fallback otherwise.
- Do not derive availability from measured generation per plant of the training weeks (that is an
  outcome, and for the test week forbidden).

## 4b – Must-run floors depending on heat demand
- Heat demand is **not** in the electricity-only build. **Approximate it from publicly available
  temperature data** (group decision):
  - Primary: hourly 2-m air temperature of 2025 from the **DWD Climate Data Center** open data
    (`opendata.dwd.de/climate_environment/CDC/observations_germany/climate/hourly/air_temperature/`,
    no key) for ~10 stations near the largest load centres (e.g. Berlin, Hamburg, München, Köln,
    Frankfurt, Stuttgart, Düsseldorf/Essen, Leipzig, Hannover, Nürnberg), weighted by population.
    Alternative without station handling: **Open-Meteo historical API** (`archive-api.open-meteo.com`, no
    key) at the same coordinates. Fallback: temperature from the model's own cutout (`data/cutout/`).
  - Temperature is weather, not a market outcome, so the whole of 2025 including the test week may be
    fetched (the weather of the test week is already in the model).
  - Heat demand index per hour: heating degree hours `h(t) = max(0, 15 °C − T(t))` (threshold as in
    PyPSA-Eur), daily mean temperature smoothed over the previous days (building inertia, e.g. BDEW-style
    geometric weighting 1, 0.5, 0.25, 0.125), shape within the day from `data/heat_load_profile_BDEW.csv`.
    A constant hot-water/process base (~15 % of winter peak) so the floor is not zero in summer.
  - Store as `workshop/heat_index_2025.csv` (hourly UTC, normalised 0..1); script and raw downloads in
    `workshop/interchange/<date>_heat-demand/` (raw in `raw/`, September guard not needed for weather,
    but no market data in this script).
- CHP share per carrier in DE from the plant list (`powerplants.csv` has a CHP flag / technology) or
  statistics (gas, hard coal, lignite, biomass, waste).
- Floor: `p_min_pu[g,t] = CHP_share_c × MIN_LOAD_c × h(t) / h_max`, capped at `p_max_pu`. `h(t)` the heat
  index; `MIN_LOAD_c` from literature. Applied in both runs (must-run is physical).
- Without unit commitment (M6) this is the LP stand-in for minimum stable load; with M6 it adds to it
  for CHP units. Avoid double counting: with M6, the floor applies to the committed CHP part only, or
  use whichever is higher.

## Adaptations after M1 (2026-12-11)
- **New 4c, do first: running costs of lignite and hard coal.** Baseline mean marginal cost lignite 112,
  hard coal 89 EUR/MWh, so coal runs before lignite (Jan: coal 1.9 vs 0.8 TWh observed, lignite 0.5 vs
  1.4). Review fuel prices (`conventional: dynamic_fuel_price: true`, ~3 min rebuild), the 2025 CO2 price
  and efficiencies, all from published 2025 values (allowed for any week). Not tuned to observed prices.
- **Biomass availability** into the 4a fallback: runs flat at 9 GW vs ~5.5 GW observed; cap by full-load
  hours from annual statistics (2024, or 2025 without September).
- Targets to check in the M1 report: Jan gas towards 1.3 TWh (baseline 0.1), lignite towards 1.4 TWh
  (0.5); Jun lignite 0.9 TWh (0).
- **Lignite in summer (open):** a heat-based floor does not explain 0.9 TWh in June. Either defer to M6
  (minimum stable load) or add a lignite minimum-load floor from literature here.
- Minor: hydro (run-of-river + reservoir) Jan 0.69 TWh vs 0.35 measured; check the ror profile.

## Tasks
1. 4a with the preferred source if available without a key, else the fallback; rerun, score row.
2. Heat index script + CSV; 4b in `calibrate()`; rerun, score row.
3. M1 diagnostics: winter week must show more thermal must-run, more negative/low prices in windy hours,
   more curtailment.
4. NOTES.md in `workshop/interchange/<date>_availability-mustrun/`; commit, push.

## Caveats
Availability and must-run shares are not tuned against observed prices. State the source of every number.
