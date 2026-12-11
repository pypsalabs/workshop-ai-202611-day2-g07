"""Fetch the TSO day-ahead wind forecast for Germany, all of 2025 except September (M2 option D).

Energy-Charts /public_power_forecast (no token), onshore and offshore, one request per month.
Only the forecast is fetched: it is published before the day-ahead auction and is before curtailment.
September 2025 is left out completely, although its forecast would be allowed (AGENTS.md): the fit then
never sees the month of the test week. The guard refuses any window that touches September.

Run from the repo root:
    pixi run python -I workshop/interchange/2026-12-11_wind-calibration/fetch_forecast_2025.py

Output: forecast_wind_2025_without_september.csv (time_utc, Wind onshore, Wind offshore; MW, hourly
mean of the published values). Raw JSON in raw/ (git-ignored).
"""

import json
import time
import urllib.error
import urllib.request
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parent
RAW = OUT / "raw"
API = ("https://api.energy-charts.info/public_power_forecast?country=de&production_type={pt}"
       "&forecast_type=day-ahead&start={start}&end={end}")
FORBIDDEN = (pd.Timestamp("2025-09-01", tz="UTC"), pd.Timestamp("2025-10-01", tz="UTC"))
# months in UTC; the year network starts 2025-01-01 00:00 UTC
MONTHS = [m for m in pd.date_range("2025-01-01", "2025-12-01", freq="MS", tz="UTC") if m.month != 9]


def guard(start: pd.Timestamp, end: pd.Timestamp) -> None:
    if start < FORBIDDEN[1] and end > FORBIDDEN[0]:
        raise ValueError(f"Refusing {start}..{end}: overlaps September 2025 (test week).")


def get(url: str, fn: Path) -> dict:
    for attempt in range(6):  # the API rate-limits (HTTP 429): back off and retry
        if fn.exists():
            break
        req = urllib.request.Request(url, headers={"User-Agent": "pypsa-workshop-client"})
        try:
            with urllib.request.urlopen(req, timeout=180) as r:
                fn.write_bytes(r.read())
        except urllib.error.HTTPError as err:
            if err.code != 429 or attempt == 5:
                raise
            time.sleep(30 * (attempt + 1))
        time.sleep(5)
    return json.loads(fn.read_text())


if __name__ == "__main__":
    RAW.mkdir(exist_ok=True)
    parts = []
    for m in MONTHS:
        start, end = m, m + pd.offsets.MonthBegin(1)
        guard(start, end)
        cols = {}
        for pt, name in [("wind_onshore", "Wind onshore"), ("wind_offshore", "Wind offshore")]:
            s, e = start.strftime("%Y-%m-%dT%H:%MZ"), end.strftime("%Y-%m-%dT%H:%MZ")
            d = get(API.format(pt=pt, start=s, end=e), RAW / f"forecast_{pt}_{m:%Y-%m}.json")
            cols[name] = pd.Series(d["forecast_values"], index=pd.to_datetime(d["unix_seconds"], unit="s"),
                                   dtype=float)
        df = pd.DataFrame(cols).resample("1h").mean()
        df = df[(df.index >= start.tz_localize(None)) & (df.index < end.tz_localize(None))]
        parts.append(df)
        print(f"{m:%Y-%m}: {len(df)} h, NaN {int(df.isna().sum().sum())}, "
              f"mean onshore {df['Wind onshore'].mean():.0f} MW, offshore {df['Wind offshore'].mean():.0f} MW")
    fc = pd.concat(parts)
    fc.index.name = "time_utc"
    assert not ((fc.index >= FORBIDDEN[0].tz_localize(None)) & (fc.index < FORBIDDEN[1].tz_localize(None))).any()
    fc.round(1).to_csv(OUT / "forecast_wind_2025_without_september.csv")
    print("total", fc.shape, "NaN", int(fc.isna().sum().sum()))
