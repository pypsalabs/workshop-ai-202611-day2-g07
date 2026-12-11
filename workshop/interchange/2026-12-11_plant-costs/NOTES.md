# D3 Fuel and CO2 prices, monthly Dec 2024 - Dec 2025

**Question.** Monthly gas, hard coal, oil (EUR/MWh_th), EUA (EUR/t) and lignite fuel cost for
Dec 2024 to Dec 2025, September 2025 excluded.

**Done.** `build_fuel_prices.py` reads the World Bank Pink Sheet already in the repo
(`data/worldbank_commodity_prices/archive/jan-2026/CMO-Historical-Data-Monthly.xlsx`, no download),
ECB monthly USD/EUR (two API calls that skip September:
`https://data-api.ecb.europa.eu/service/data/EXR/M.USD.EUR.SP00.A?startPeriod=2024-12&endPeriod=2025-08`
and `...startPeriod=2025-10&endPeriod=2025-12`), and the EEX primary auction reports 2025 and 2024
(`https://public.eex-group.com/eex/eua-auction-report/emission-spot-primary-market-auction-report-2025-data.xlsx`,
`...-2024-data.xlsx`). All input rows dated September 2025 are dropped before any calculation; the
September row is written with `status=excluded` and no value. Retrieved 2026-12-11.

Conversions: gas USD/MMBtu / (USD/EUR) / 0.29307; coal USD/t / (USD/EUR) / (25.1/3.6 MWh/t);
oil USD/bbl / (USD/EUR) / 1.6998 MWh/bbl (5.8 MMBtu/bbl, EIA convention, identical to
`BBL_PER_MWH = 0.5883` in `scripts/build_monthly_prices.py`). Coal column: "Coal, South African **"
(present for all months; Australian fallback not needed). Prices are nominal.

**Result** (EUR/MWh_th; CO2 EUR/t):

| Month | gas | coal | oil | CO2 | lignite | USD/EUR |
|---|---|---|---|---|---|---|
| 2024-12 | 45.12 | 14.44 | 41.45 | 67.39 | 2.3 | 1.0479 |
| 2025-01 | 48.33 | 14.31 | 45.01 | 75.90 | 2.3 | 1.0354 |
| 2025-02 | 50.27 | 13.83 | 42.46 | 75.72 | 2.3 | 1.0413 |
| 2025-03 | 41.79 | 13.01 | 39.51 | 68.76 | 2.3 | 1.0807 |
| 2025-04 | 35.27 | 12.22 | 35.54 | 64.21 | 2.3 | 1.1214 |
| 2025-05 | 35.29 | 12.00 | 33.49 | 70.52 | 2.3 | 1.1278 |
| 2025-06 | 36.64 | 11.68 | 36.50 | 72.12 | 2.3 | 1.1516 |
| 2025-07 | 33.96 | 11.50 | 35.75 | 69.99 | 2.3 | 1.1677 |
| 2025-08 | 32.70 | 11.50 | 34.50 | 70.96 | 2.3 | 1.1631 |
| 2025-09 | excluded | | | | | |
| 2025-10 | 31.94 | 11.29 | 32.70 | 77.92 | 2.3 | 1.1630 |
| 2025-11 | 30.76 | 11.36 | 32.37 | 80.70 | 2.3 | 1.1560 |
| 2025-12 | 27.63 | 11.13 | 31.51 | 82.74 | 2.3 | 1.1709 |

Gas falls from ~48 to ~28 EUR/MWh_th over the year; the cost database value (42.90) fits only
Q1. CO2 auction prices 64-83 EUR/t (fallback 74 not needed). Lignite 2.3 EUR/MWh_th (Fraunhofer ISE
2024, Tabelle 5, p. 19) is far below the cost database 7.94.

**Assumptions.**
- CO2 = unweighted mean of all successful EEX primary auctions in the month (CAP3 EU, DE, PL, NI),
  auction clearing price; low/high = monthly min/max. Auction prices track the secondary market
  closely but are not the EUA futures settlement.
- Lignite = mining (variable) cost, constant over the year (ISE 2024 assumes it constant to 2045);
  one source only, no range.
- Oil heat content 5.8 MMBtu/bbl (HHV-type convention; LHV would be ~6 % lower) chosen to match the model.
- Monthly averages of August 2025 used (known before the test week); September 2025 not used.

**Note for the orchestrator.** `scripts/build_monthly_prices.py` smooths with a *centred* rolling
window (`fuel_price_rolling_window`), so the model's own price for a month also uses later months,
including September 2025 from the World Bank file. Not changed here (no edits to `scripts/`).

**Gaps.** None (September deliberately excluded).

**Files.** `build_fuel_prices.py`, `fuel_prices_2025.csv`, `raw/` (ECB CSVs, EEX xlsx, ISE PDF; git-ignored).
Rerun:
`pixi run python -I workshop/interchange/2026-12-11_plant-costs/build_fuel_prices.py data/worldbank_commodity_prices/archive/jan-2026/CMO-Historical-Data-Monthly.xlsx <dir>/raw/ecb_usd_eur_2024-12_2025-08.csv <dir>/raw/ecb_usd_eur_2025-10_2025-12.csv <dir>/raw/eex/auction2025.xlsx <dir>/fuel_prices_2025.csv <dir>/raw/eex/auction2024.xlsx`
