"""Fetch observed cross-border exchanges of Germany for the two training weeks.

Energy-Charts public API (no token):
  /cbpf  cross-border physical flows
  /cbet  cross-border electricity trading (scheduled commercial exchanges)

Only the training weeks plus their two lead-in days are fetched. The test week
(15 to 21 September 2025) is off limits (AGENTS.md); the guard below refuses any
window that touches September 2025.

Run from the repo root (isolated mode, the raw folder holds downloaded data):
    pixi run python -I workshop/interchange/2026-12-11_diagnostics/fetch_crossborder.py

Output: crossborder_{physical,commercial}_<monday>.csv, hourly, UTC, GW,
one column per neighbour, sign as published by Energy-Charts (checked against
the model in diagnostics.py).
"""

import json
import urllib.request
from pathlib import Path

import pandas as pd

OUT = Path(__file__).resolve().parent
RAW = OUT / "raw"
API = "https://api.energy-charts.info/{ep}?country=de&start={start}&end={end}"
ENDPOINTS = {"physical": "cbpf", "commercial": "cbet"}

# Monday of the week -> fetched window (local lead-in Sat 00:00 Berlin to Mon 00:00 Berlin
# after the week), written in UTC with an hour margin on both sides.
WINDOWS = {
    "2025-01-06": ("2025-01-03T22:00Z", "2025-01-13T00:00Z"),
    "2025-06-23": ("2025-06-20T21:00Z", "2025-06-29T23:00Z"),
}
FORBIDDEN = (pd.Timestamp("2025-09-01", tz="UTC"), pd.Timestamp("2025-10-01", tz="UTC"))


def guard(start: str, end: str) -> None:
    s, e = pd.Timestamp(start), pd.Timestamp(end)
    if s < FORBIDDEN[1] and e > FORBIDDEN[0]:
        raise ValueError(f"Refusing {start}..{end}: overlaps September 2025 (test week).")


def fetch(ep: str, start: str, end: str, fn: Path) -> dict:
    guard(start, end)
    if not fn.exists():
        url = API.format(ep=ep, start=start, end=end)
        req = urllib.request.Request(url, headers={"User-Agent": "pypsa-workshop-client"})
        with urllib.request.urlopen(req, timeout=120) as r:
            fn.write_bytes(r.read())
    return json.loads(fn.read_text())


def to_hourly(d: dict) -> pd.DataFrame:
    idx = pd.to_datetime(d["unix_seconds"], unit="s")  # naive UTC
    df = pd.DataFrame({c["name"]: c["data"] for c in d["countries"]}, index=idx, dtype=float)
    return df.resample("1h").mean()


if __name__ == "__main__":
    RAW.mkdir(exist_ok=True)
    for week, (start, end) in WINDOWS.items():
        for kind, ep in ENDPOINTS.items():
            d = fetch(ep, start, end, RAW / f"{ep}_{week}.json")
            df = to_hourly(d)
            df.index.name = "time_utc"
            df.round(4).to_csv(OUT / f"crossborder_{kind}_{week}.csv")
            print(week, kind, df.shape, "NaN:", int(df.isna().sum().sum()),
                  "mean sum GW:", round(df["sum"].mean(), 2))
