# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
# SPDX-License-Identifier: MIT
"""Build the hourly heat-demand index 2025 for Germany (D4).

Usage:
  pixi run python -I build_heat_index.py <raw_openmeteo_dir> <bdew_profile_csv> <out_csv> <out_fig_stem> <repo_root>

Method (fixed by the task, workshop/plan/D_auftrag_autonom.md, D4):
  1. Population-weighted mean of hourly 2 m temperature (Open-Meteo archive, UTC) of 12 cities.
  2. Daily mean per local (Europe/Berlin) calendar day; smoothed with weights 1, 0.5, 0.25, 0.125
     (today, yesterday, 2 days, 3 days back), normalised by the sum of weights actually available.
  3. Heating degrees HD(d) = max(0, 15 - T_smooth(d)).
  4. Hourly space heat = HD(d) * shape(local hour, weekday/weekend), shape = mean of BDEW columns
     'residential space' and 'services space' (district heating serves both), normalised to daily mean 1.
  5. Hot-water base = 0.15 * winter peak of the hourly space-heat series (constant).
  6. index = (space + base) / max(space + base)  -> 0..1, annual max = 1.
Weather only; no market data is read.
"""

import json
import sys
from pathlib import Path

import numpy as np
import pandas as pd

WEIGHTS = {  # million inhabitants (task D4)
    "berlin": 3.7, "hamburg": 1.9, "muenchen": 1.5, "koeln": 1.1, "frankfurt": 0.77,
    "stuttgart": 0.63, "duesseldorf": 0.63, "leipzig": 0.62, "dortmund": 0.59,
    "essen": 0.58, "hannover": 0.55, "nuernberg": 0.53,
}
SMOOTH = [1.0, 0.5, 0.25, 0.125]
T_HEAT = 15.0
BASE_SHARE = 0.15


def main(raw_dir, bdew_csv, out_csv, fig_stem, repo_root):
    raw_dir = Path(raw_dir)
    temps = {}
    for city in WEIGHTS:
        d = json.loads((raw_dir / f"{city}.json").read_text())
        assert d["timezone"] == "GMT"
        idx = pd.to_datetime(d["hourly"]["time"]).tz_localize("UTC")
        temps[city] = pd.Series(d["hourly"]["temperature_2m"], index=idx, dtype=float)
    T = pd.DataFrame(temps)
    assert len(T) == 8760, len(T)
    assert T.notna().all().all(), T.isna().sum()
    w = pd.Series(WEIGHTS)
    t_de = (T[w.index] * w).sum(axis=1) / w.sum()

    local = t_de.index.tz_convert("Europe/Berlin")
    ldate = pd.Series(local.date, index=t_de.index)
    t_day = t_de.groupby(ldate.values).mean()  # local days (first/last partial)
    vals = t_day.values
    sm = np.empty_like(vals)
    for i in range(len(vals)):
        num = den = 0.0
        for k, wk in enumerate(SMOOTH):
            if i - k >= 0:
                num += wk * vals[i - k]
                den += wk
        sm[i] = num / den
    t_smooth = pd.Series(sm, index=t_day.index)
    hd = (T_HEAT - t_smooth).clip(lower=0)

    prof = pd.read_csv(bdew_csv, index_col=0)
    shape_wd = (prof["residential space weekday"] + prof["services space weekday"]) / 2
    shape_we = (prof["residential space weekend"] + prof["services space weekend"]) / 2
    shape_wd /= shape_wd.mean()
    shape_we /= shape_we.mean()
    weekend = np.asarray(local.dayofweek >= 5)
    hour = np.asarray(local.hour)
    shape = np.where(weekend, shape_we.values[hour], shape_wd.values[hour])

    space = pd.Series(hd.loc[ldate.values].values * shape, index=t_de.index)
    winter = space.index.month.isin([1, 2, 3, 10, 11, 12])
    base = BASE_SHARE * space[winter].max()
    total = space + base
    idx = total / total.max()

    out = pd.DataFrame({"heat_index": idx.round(5)})
    out.index = out.index.strftime("%Y-%m-%d %H:%M:%S")
    out.index.name = "snapshot"
    out.to_csv(out_csv)

    # also store the national temperature and daily values for checks
    side = Path(out_csv).with_name("heat_index_inputs_hourly.csv")
    pd.DataFrame({"t_de_weighted_C": t_de.round(3), "space_heat_raw": space.round(4),
                  "heat_index": idx.round(5)}).to_csv(side)

    # checks
    m = idx.groupby(idx.index.month).mean()
    print("n =", len(idx), "min", round(idx.min(), 4), "max", round(idx.max(), 4))
    print("monthly mean index:\n", m.round(3).to_string())
    print("winter mean", round(idx[winter].mean(), 3), "summer mean", round(idx[~winter].mean(), 3))
    print("base level (share of max)", round(base / total.max(), 4))
    print("T_de annual mean", round(t_de.mean(), 2), "min", round(t_de.min(), 1), "max", round(t_de.max(), 1))
    assert len(idx) == 8760 and idx.max() == 1 and idx.min() > 0
    assert idx[winter].mean() > idx[~winter].mean()

    # figure
    import matplotlib.pyplot as plt
    sys.path.insert(0, str(Path(repo_root) / "workshop/plotstyle"))
    import studystyle as st
    st.use()
    fig, ax = plt.subplots(figsize=(5.6, 3.4))
    daily = idx.groupby(idx.index.tz_convert("Europe/Berlin").date).mean()
    ax.plot(idx.index, idx.values, color="#c4c4c4", lw=0.3)
    ax.plot(pd.to_datetime(daily.index).tz_localize("Europe/Berlin"), daily.values,
            color="#0072B2", lw=1.2)
    ax.set_ylim(0, 1.05)
    ax.set_title("Heat demand index, Germany, 2025, 0..1", loc="left")
    st.legend_squares(ax, [("#c4c4c4", "hourly"), ("#0072B2", "daily mean")], loc="upper center")
    fig.savefig(f"{fig_stem}.png", dpi=300)
    fig.savefig(f"{fig_stem}.pdf")


if __name__ == "__main__":
    main(*sys.argv[1:6])
