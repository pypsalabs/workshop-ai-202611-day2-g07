# D8 Validation prices (DE-LU day-ahead, four validation weeks)

**Question.** Observed day-ahead price DE-LU, hourly UTC, for the validation weeks starting
2025-03-10, 2025-05-12, 2025-08-18, 2025-10-20 (Monday 00:00 UTC to Sunday 23:00 UTC).

**Done.** `fetch_prices.py` makes one Energy-Charts API call per week
(`https://api.energy-charts.info/price?bzn=DE-LU&start=<Mon>T00:00Z&end=<Sun>T23:45Z`, retrieved
2026-12-11), with a hard block that aborts if any day touched by a request (±1 day) lies in
September 2025, and a second check on the response timestamps. Quarter-hour values (week of
2025-10-20, since the 15-min day-ahead auction from 1 Oct 2025) are averaged to hours.

**Result.** Four files with 168 hourly values each, no gaps:

| Week | n | NaN | min / mean / max EUR/MWh | raw resolution |
|---|---|---|---|---|
| 2025-03-10 | 168 | 0 | 0.19 / 110.51 / 205.02 | 60 min |
| 2025-05-12 | 168 | 0 | -35.00 / 68.88 / 223.58 | 60 min |
| 2025-08-18 | 168 | 0 | -7.45 / 80.34 / 197.42 | 60 min |
| 2025-10-20 | 168 | 0 | -0.73 / 57.46 / 296.48 | 15 min, averaged |

**Assumptions.**
- Week window = Monday 00:00 UTC to Sunday 23:00 UTC as ordered. Note: the observed training files
  (`data/backcast/observed/2025-01-06.csv`) start at Sunday 23:00 UTC (= Monday 00:00 CET), i.e. the
  local week. If the scoring uses the local week, the validation windows are shifted by 1 h (winter)
  or 2 h (summer); refetch with the shifted start if needed.
- Format: columns `time_utc, price_eur_mwh` (no curtailment column; curtailment not requested).

**Gaps.** None.

**Files.** `fetch_prices.py`, `prices_2025-03-10.csv`, `prices_2025-05-12.csv`, `prices_2025-08-18.csv`,
`prices_2025-10-20.csv`, `raw/price_<monday>.json` (git-ignored).
Rerun: `pixi run python -I workshop/interchange/2026-12-11_validation/fetch_prices.py workshop/interchange/2026-12-11_validation`
