# Wind fit: data (fit itself is macro step M2, `workshop/plan/M2_wind.md`)

**Question:** Is measured wind output, and wind availability before curtailment, available without an
ENTSO-E key for the training weeks?

**Done:** `fetch_wind.py` (run with `pixi run python -I ...`) fetches from Energy-Charts (no token), for
4–12 Jan and 21–29 Jun 2025 only, with a guard against September:
`/public_power?country=de` (measured, after curtailment) and `/public_power_forecast` (TSO day-ahead
forecast, onshore and offshore, before curtailment). Raw JSON in `raw/` (not committed).

**Result:** Yes. Forecast ≈ measured on weekly totals (+1 % Jan, ±0 Jun); the model is far above both
(onshore Jan 4962 vs 3961 GWh, offshore ~2×). Forecast − measured correlates with observed TSO
curtailment (0.36 Jan, 0.58 Jun), so the forecast is a noisy but usable pre-curtailment target.
Table and details: `workshop/plan/M2_wind.md`.

**Files:** `measured_generation_<monday>.csv` (all production types, MW, hourly UTC),
`forecast_wind_<monday>.csv` (`Wind onshore`, `Wind offshore`, MW, hourly UTC).

## Preparation for M2 (2026-12-11)

**Question:** Where is the offshore capacity in the model compared with reality, and how much does moving
it change the available energy?

**Done:** `prepare_offshore.py` (run from repo root). Published split from Deutsche WindGuard, *Status des
Offshore-Windenergieausbaus in Deutschland, Jahr 2024* (PDF in `raw/`, not committed): at 31.12.2024
North Sea 7,391 MW (Lower Saxony 5,257, Schleswig-Holstein 2,135), Baltic 1,831 MW
(Mecklenburg-Vorpommern) → `offshore_by_sea_reference.csv`.

**Result:** the model puts 4.9 GW at Baltic nodes (published 1.8). Relocating to the published share
(keeping the 9.5 GW total) lowers available offshore energy by only 2–3 % (Jan 1077 → 1051 GWh, Jun
1130 → 1104; forecast 549 / 558). The factor of 2 lies in the profile, so the fitted curve does the main
work; relocation fixes where the power enters the grid.

**Files:** `offshore_by_sea_reference.csv`, `offshore_nodes_model.csv`, `offshore_relocation_effect.csv`.
