"""D6: seasonal published transfer capacities per German border -> ntc_seasonal.csv, ntc_vs_model.csv.

No market data is fetched here; values are transcribed from documents in raw/ (see NOTES.md).
Test week guard: no source covering September 2025 observations is used (NTCs are pre-auction data).
Usage: pixi run python -I build_ntc.py <outdir>
"""
import sys
from pathlib import Path

import pandas as pd

out = Path(sys.argv[1])
RET = "2026-12-11"
ELCOM = ("ElCom 'ElCom in 2025: A brief overview' (May 2026), p.4 map 'Energy imports and exports', "
         "blue boxes = NTC annual average 2025 in MW, source Swissgrid; "
         "https://www.elcom.admin.ch/fileservice/sdweb-docs-prod-elcomadminch-files/files/2026/05/06/"
         "8474810a-9e4c-4d40-9230-331af1f81567.pdf")
DEA = ("Danish Energy Agency, 'Danish electricity market implementation plan (Art. 20 Reg. 2019/943)', "
       "Sept 2025, p.38 Table 5 (2025 capacity, import capacity; source Energinet): DK1-DE 2500 MW, "
       "DK2-DE Kontek 600 MW + Kriegers Flak 400 MW; https://ens.dk/media/7817/download")
CORE = ("flow-based Core CCR since 2022-06-08 (no NTC); MaxBex only as JAO mass data (excluded by task); "
        "ACER MMR per-border MW not found within 3 sources")
LU = "DE-LU is one bidding zone: no cross-zonal capacity exists"

# border, direction, MW, low, high, source, status, note
base = [
    ("DE-CH", "DE->CH", 1146, ELCOM, "derived", "annual average 2025 applied to both seasons (no seasonal value found)"),
    ("DE-CH", "CH->DE", 3867, ELCOM, "derived", "annual average 2025 applied to both seasons (no seasonal value found)"),
    ("DE-DK", "DE->DK", 3500, DEA, "derived", "nominal 2025 trade capacity, sum DK1+DK2 borders; table states import (into DK) capacity, symmetric assumed; no seasonal value"),
    ("DE-DK", "DK->DE", 3500, DEA, "derived", "nominal 2025 trade capacity, sum DK1+DK2 borders, symmetric assumed; no seasonal value"),
]
rows = []
for season in ("winter", "summer"):
    for b, d, mw, src, st, note in base:
        rows.append(dict(group="ntc", item=b, quantity=d, value=mw, low="", high="", unit="MW",
                         season=season, source=src, retrieved=RET, status=st, note=note))
    for c in ("AT", "BE", "CZ", "FR", "NL", "PL"):
        for d in (f"DE->{c}", f"{c}->DE"):
            rows.append(dict(group="ntc", item=f"DE-{c}", quantity=d, value="", low="", high="", unit="MW",
                             season=season, source=CORE, retrieved=RET, status="not_found",
                             note="fallback s_max_pu 0.7"))
    for d in ("DE->LU", "LU->DE"):
        rows.append(dict(group="ntc", item="DE-LU", quantity=d, value="", low="", high="", unit="MW",
                         season=season, source=LU, retrieved=RET, status="not_found",
                         note="same bidding zone; fallback s_max_pu 0.7"))
ntc = pd.DataFrame(rows)
ntc.to_csv(out / "ntc_seasonal.csv", index=False)

MODEL_GW = dict(CH=14.0, NL=9.5, AT=7.0, DK=5.6, PL=4.9, CZ=4.8, FR=4.4, LU=2.8, BE=1.0)
vs = []
for season in ("winter", "summer"):
    for c, gw in MODEL_GW.items():
        sub = ntc[(ntc.item == f"DE-{c}") & (ntc.season == season)]
        vals = pd.to_numeric(sub.value, errors="coerce").dropna()
        if len(vals) == 2:
            ntc_min = vals.min() / 1000
            s = round(0.7 * min(1.0, ntc_min / gw), 4)
            st, src = "derived", "ntc_seasonal.csv; model usable capacity from M5_borders.md"
        else:
            ntc_min, s, st, src = "", 0.7, "not_found", "no published NTC; fallback 0.7 (task rule)"
        vs.append(dict(group="ntc", item=f"DE-{c}", quantity="s_max_pu", value=s, low="", high="",
                       unit="p.u.", season=season, source=src, retrieved=RET, status=st,
                       ntc_min_gw=ntc_min, model_gw=gw,
                       flag="far below 0.7" if isinstance(s, float) and s < 0.35 else ""))
pd.DataFrame(vs).to_csv(out / "ntc_vs_model.csv", index=False)
print(pd.DataFrame(vs)[["item", "season", "ntc_min_gw", "model_gw", "value", "status", "flag"]])
