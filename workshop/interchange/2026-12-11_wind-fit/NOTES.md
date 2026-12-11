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
