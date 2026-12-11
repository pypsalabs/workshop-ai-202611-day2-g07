# M4 – Plant costs, unavailability and must-run floors

Run order: 2nd, right after M2. Sub-steps in this order, each its own run and score row:
**4c costs → 4a availability → 4b CHP must-run → 4d lignite floor.**
4c is split off as `M4_1_costs.md` (runs first); 4a, 4b, 4d take their inputs from D4
(`D_sources_M4_M5_M3.md`).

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
- **4c, do first: running costs of the thermal fleet.**
  1. *Fuel and CO2 prices of 2025* from published values (monthly fuel prices with
     `conventional: dynamic_fuel_price: true`, ~3 min rebuild, or values set in `calibrate()`; EUA
     price 2025). Allowed for any week.
  2. *Efficiencies:* plant-specific values exist for 99 % of lignite capacity (0.33–0.43); only units of a
     few MW lack one. No filling needed; check hard coal (68 % of capacity with a value) and gas (54 %).
     *(Corrected 2026-12-11.)* The lignite/coal cost gap comes from fuel prices and CO2 intensity (see
     `M4_1_costs.md`).
  3. *Cost spread within a node:* each node merges all plants of a carrier into one block with one
     efficiency, so supply rises in large steps (M1 report, section 6: model coal 0 → 9 → 15 GW, observed
     a gradual slope). Split each German thermal generator into 2–3 efficiency classes from the units at
     that bus in `powerplants.csv` (same total `p_nom`, own `marginal_cost` each). Holds for any week.
- **Biomass availability** into the 4a fallback: runs flat at 9 GW vs ~5.5 GW observed; cap by full-load
  hours from annual statistics (2024, or 2025 without September).
- **4b widened:** must-run is not only lignite. At prices ≤ 0 in June about 9 GW thermal still ran
  (lignite 2.9, hard coal 1.1, gas 1.2, biomass+waste 4.2 GW; context, not targets). Apply the CHP
  floor to every carrier with CHP units (gas, hard coal, lignite, biomass, waste; share from the CHP flag
  `Set == 'CHP'` in `powerplants.csv`), plus a constant industrial base for gas from statistics.
- Targets to check in the M1 report: Jan gas towards 1.3 TWh (baseline 0.1), lignite towards 1.4 TWh
  (0.5); Jun lignite 0.9 TWh (0).
- **Lignite minimum operation: options (decision below).** Context, not a fit target: observed lignite
  (scored hours) Jan 3.1 / 8.3 / 12.6 GW min / mean / max, Jun 2.5 / 5.4 / 9.9 GW; in June hours with price
  ≤ 0 still 2.9 GW. Model: 0 in June. Capacity 15.0 GW.
  - **A. Leave to M6 (unit commitment).** + The real mechanism (minimum stable load ~35–50 %, start-up
    cost, minimum up/down times of 6–10 h) from `data/unit_commitment.csv`; also creates evening peaks; no
    extra parameter, no double counting. − M6 is the slowest and riskiest step (may fall back to linearised
    UC); M3 and M5 are judged with lignite still wrong; summer shutdown may persist if prices stay low for
    longer than the minimum down time.
  - **B. LP floor in M4:** `p_min_pu = MIN_LIG × p_max_pu` for DE lignite, `MIN_LIG` from literature
    (technical minimum load, conventional must-run studies, e.g. BNetzA/Consentec), applied after 4a.
    + Seconds per solve; produces the residual must-run behind negative prices; easy to explain.
    − Per node all units are aggregated, so a floor forces every unit online (overstates in maintenance
    periods); a range in the literature tempts tuning; must be removed or reduced when M6 adds UC.
  - **C. Fix the cost first (4c) and look again.** + Needed anyway; may move lignite ahead of coal and
    restore winter baseload. − With CO2 at ~74 EUR/t lignite stays near gas cost; unlikely to explain
    2.5 to 2.9 GW at negative prices in June.
  - **D. Reserve requirement** (published FCR/aFRR volumes, regelleistung.net, allowed): online thermal
    units must hold up/down reserve, as a constraint in `custom_extra_functionality`. + Physical, sourced,
    any week. − More work; in an LP it acts as a floor on all thermal plants, not specifically lignite.
  - **Adopted (2026-12-11): C, then B.** C is task 4c. Then **4d**: `p_min_pu = MIN_LIG × p_max_pu` for
    German lignite after 4a, `MIN_LIG` from literature (state the source), removed or reduced when M6
    adds unit commitment. Reason: M5 and M3 are judged with a realistic thermal base.
- Minor: hydro (run-of-river + reservoir) Jan 0.69 TWh vs 0.35 measured; check the ror profile.

## Tasks
1. 4a with the preferred source if available without a key, else the fallback; rerun, score row.
2. Heat index script + CSV; 4b in `calibrate()`; rerun, score row.
3. M1 diagnostics: winter week must show more thermal must-run, more negative/low prices in windy hours,
   more curtailment.
4. NOTES.md in `workshop/interchange/<date>_availability-mustrun/`; commit, push.

## Caveats
Availability and must-run shares are not tuned against observed prices. State the source of every number.
