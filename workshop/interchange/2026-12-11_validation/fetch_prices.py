"""D8: fetch DE-LU day-ahead prices for the four validation weeks from Energy-Charts.

Usage: pixi run python -I fetch_prices.py <outdir>
One API call per week. Hard block against any date in September 2025 (test week).
Output: raw/price_<monday>.json and prices_<monday>.csv (time_utc, price_eur_mwh),
hourly UTC, Monday 00:00 UTC to Sunday 23:00 UTC (168 values).
"""
import json
import sys
import urllib.request
from pathlib import Path

import pandas as pd

WEEKS = ["2025-03-10", "2025-05-12", "2025-08-18", "2025-10-20"]


def blocked(ts):
    return ts.year == 2025 and ts.month == 9


def main(outdir):
    outdir = Path(outdir)
    (outdir / "raw").mkdir(parents=True, exist_ok=True)
    for monday in WEEKS:
        start = pd.Timestamp(monday, tz="UTC")
        end = start + pd.Timedelta(hours=167)
        # hard block: every day touched by the request
        for d in pd.date_range(start.normalize() - pd.Timedelta(days=1), end + pd.Timedelta(days=1), freq="D"):
            if blocked(d):
                raise SystemExit(f"BLOCKED: request touches September 2025 ({d.date()})")
        url = (
            "https://api.energy-charts.info/price?bzn=DE-LU"
            f"&start={start.strftime('%Y-%m-%dT%H:%MZ')}&end={(end + pd.Timedelta(minutes=45)).strftime('%Y-%m-%dT%H:%MZ')}"
        )
        raw = outdir / "raw" / f"price_{monday}.json"
        if not raw.exists():
            req = urllib.request.Request(url, headers={"User-Agent": "backcast-workshop-client"})
            with urllib.request.urlopen(req, timeout=60) as r:
                raw.write_bytes(r.read())
        d = json.loads(raw.read_text())
        s = pd.Series(d["price"], index=pd.to_datetime(d["unix_seconds"], unit="s", utc=True), dtype=float)
        assert not any(blocked(t) for t in s.index), "September 2025 in response"
        s = s[(s.index >= start) & (s.index < end + pd.Timedelta(hours=1))]
        h = s.resample("1h").mean()
        h = h.reindex(pd.date_range(start, end, freq="1h"))
        n_sub = s.groupby(s.index.floor("1h")).size()
        print(monday, url, "raw points", len(s), "per hour", sorted(n_sub.unique()),
              "hours", len(h), "NaN", int(h.isna().sum()),
              "min/mean/max %.2f/%.2f/%.2f" % (h.min(), h.mean(), h.max()))
        out = pd.DataFrame({"price_eur_mwh": h.round(3)})
        out.index = out.index.tz_localize(None)
        out.index.name = "time_utc"
        out.to_csv(outdir / f"prices_{monday}.csv")


if __name__ == "__main__":
    main(sys.argv[1])
