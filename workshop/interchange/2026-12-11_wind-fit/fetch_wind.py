"""Fetch measured German public net generation for the two training weeks.

Energy-Charts /public_power?country=de (Bundesnetzagentur | SMARD.de and others,
no token). Only the training weeks plus their two lead-in days; the guard refuses
any window that touches September 2025 (test week, AGENTS.md).

Run from the repo root:
    pixi run python -I workshop/interchange/2026-12-11_wind-fit/fetch_wind.py

Output, hourly, UTC, MW:
  measured_generation_<monday>.csv  all production types (after curtailment)
  forecast_wind_<monday>.csv        TSO day-ahead forecast, onshore and offshore (before curtailment)
"""

import json
import urllib.request
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parent
RAW = OUT / "raw"
API = "https://api.energy-charts.info/public_power?country=de&start={start}&end={end}"
# TSO day-ahead forecast of feed-in: published before the auction, not reduced by redispatch,
# so a proxy for availability before curtailment.
API_FC = ("https://api.energy-charts.info/public_power_forecast?country=de&production_type={pt}"
          "&forecast_type=day-ahead&start={start}&end={end}")
WINDOWS = {
    "2025-01-06": ("2025-01-03T22:00Z", "2025-01-13T00:00Z"),
    "2025-06-23": ("2025-06-20T21:00Z", "2025-06-29T23:00Z"),
}
FORBIDDEN = (pd.Timestamp("2025-09-01", tz="UTC"), pd.Timestamp("2025-10-01", tz="UTC"))


def get(url: str, fn: Path) -> dict:
    if not fn.exists():
        req = urllib.request.Request(url, headers={"User-Agent": "pypsa-workshop-client"})
        with urllib.request.urlopen(req, timeout=120) as r:
            fn.write_bytes(r.read())
    return json.loads(fn.read_text())


def guard(start: str, end: str) -> None:
    s, e = pd.Timestamp(start), pd.Timestamp(end)
    if s < FORBIDDEN[1] and e > FORBIDDEN[0]:
        raise ValueError(f"Refusing {start}..{end}: overlaps September 2025 (test week).")


if __name__ == "__main__":
    RAW.mkdir(exist_ok=True)
    for week, (start, end) in WINDOWS.items():
        guard(start, end)
        d = get(API.format(start=start, end=end), RAW / f"public_power_{week}.json")
        idx = pd.to_datetime(d["unix_seconds"], unit="s")
        df = pd.DataFrame({c["name"]: c["data"] for c in d["production_types"]}, index=idx,
                          dtype=float).resample("1h").mean()
        df.index.name = "time_utc"
        df.round(1).to_csv(OUT / f"measured_generation_{week}.csv")
        print(week, df.shape, "NaN wind:",
              int(df[["Wind onshore", "Wind offshore"]].isna().sum().sum()),
              "mean onshore/offshore MW:", round(df["Wind onshore"].mean()),
              round(df["Wind offshore"].mean()))

        fc = {}
        for pt, name in [("wind_onshore", "Wind onshore"), ("wind_offshore", "Wind offshore")]:
            d = get(API_FC.format(pt=pt, start=start, end=end), RAW / f"forecast_{pt}_{week}.json")
            fc[name] = pd.Series(d["forecast_values"], index=pd.to_datetime(d["unix_seconds"], unit="s"),
                                 dtype=float)
        fc = pd.DataFrame(fc).resample("1h").mean()
        fc.index.name = "time_utc"
        fc.round(1).to_csv(OUT / f"forecast_wind_{week}.csv")
        print(week, "forecast", fc.shape, "NaN:", int(fc.isna().sum().sum()),
              "mean onshore/offshore MW:", round(fc["Wind onshore"].mean()),
              round(fc["Wind offshore"].mean()))
