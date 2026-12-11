"""Preview for the M2 follow-up options (OPTIONS.md): the fit of fit_wind.py with other targets.

Run from the repo root (about 1 minute, no solve, does not touch workshop/wind_calibration.csv):
    pixi run python workshop/interchange/2026-12-11_wind-calibration/options_preview.py

Targets compared, per hour of the scored training weeks:
  forecast            TSO day-ahead forecast (what M2.2 uses)
  max(fc, measured)   option A: measured output is a lower bound of availability (output <= availability)
Same knots, smoothness weight and inputs as fit_wind.py. Writes options_preview/{knots,stats}.csv.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
import pypsa
from scipy.optimize import lsq_linear

sys.path.insert(0, ".")
sys.path.insert(0, "workshop")
from calibration import relocate_offshore  # noqa: E402

from scripts.backcast.common import week_window  # noqa: E402

HERE = Path(__file__).parent
OUT = HERE / "options_preview"
OUT.mkdir(exist_ok=True)
DATA = Path("workshop/interchange/2026-12-11_wind-fit")
OBS = Path("data/backcast/observed")
WEEKS = ["2025-01-06", "2025-06-23"]
SMOOTH, WAKE = 0.03, 0.8855
TECH = {"onwind": ("Wind onshore", [0.0, 0.1, 0.25, 0.45, 0.7, 1.0]),
        "offwind": ("Wind offshore", [0.0, 0.15, 0.3, 0.5, 0.7, WAKE])}


def fit(pmax, p_nom, b, knots):
    k = np.asarray(knots)
    A = np.einsum("tgk,g->tk", np.clip((pmax[..., None] - k[:-1]) / np.diff(k), 0, 1), p_nom)
    w = np.diff(k)
    D = np.zeros((len(w) - 1, len(w)))
    for i in range(len(w) - 1):
        D[i, i], D[i, i + 1] = -1 / w[i], 1 / w[i + 1]
    R = SMOOTH * p_nom.sum() * np.sqrt(len(b)) * D
    x = lsq_linear(np.vstack([A, R]), np.concatenate([b, np.zeros(len(R))]), bounds=(0, 1)).x
    y = np.concatenate([[0.0], np.cumsum(x / max(1, x.sum()))])
    if k[-1] < 1:
        k, y = np.append(k, 1.0), np.append(y, y[-1])
    return k, y


n = pypsa.Network("resources/de-backcast-2025/networks/backcast_2025.nc")
relocate_offshore(n)
de = n.generators.bus.map(n.buses.country) == "DE"
hours = [n.snapshots[(n.snapshots >= s) & (n.snapshots < e)]
         for s, e in (week_window(w, 2, "Europe/Berlin")[1:] for w in WEEKS)]
sns = hours[0].append(hours[1])
read = lambda f: pd.concat([pd.read_csv(f(w), index_col=0, parse_dates=True).reindex(h)  # noqa: E731
                            for w, h in zip(WEEKS, hours)])
fc = read(lambda w: DATA / f"forecast_wind_{w}.csv")
ms = read(lambda w: DATA / f"measured_generation_{w}.csv")
curt = read(lambda w: OBS / f"{w}.csv").curtailment_mw.values

knots, stats, after_all = [], [], {}
for target_name in ["forecast", "max(fc, measured)"]:
    after_all[target_name] = 0
    for tech, (col, k) in TECH.items():
        g = n.generators.index[de & n.generators.carrier.str.startswith(tech)]
        p_nom, pmax = n.generators.p_nom[g].values, n.generators_t.p_max_pu.loc[sns, g].values
        b = fc[col].values if target_name == "forecast" else np.maximum(fc[col].values, ms[col].values)
        x, y = fit(pmax, p_nom, b, k)
        knots += [(target_name, tech, xi, yi) for xi, yi in zip(x, y)]
        after = np.interp(pmax, x, y) @ p_nom
        after_all[target_name] = after_all[target_name] + after
        for w, h in zip(WEEKS, hours):
            m = sns.isin(h)
            stats.append({"target": target_name, "technology": tech, "week": w,
                          "after_gwh": after[m].sum() / 1e3, "target_gwh": b[m].sum() / 1e3,
                          "forecast_gwh": fc[col].values[m].sum() / 1e3,
                          "measured_gwh": ms[col].values[m].sum() / 1e3,
                          "after_peak_gw": after[m].max() / 1e3, "f_max": y.max(),
                          "hours_below_measured": int((after[m] < ms[col].values[m]).sum()),
                          "gwh_below_measured": np.clip(ms[col].values[m] - after[m], 0, None).sum() / 1e3})
    for w, h in zip(WEEKS, hours):
        m = sns.isin(h)
        res = after_all[target_name][m] - (ms["Wind onshore"].values[m] + ms["Wind offshore"].values[m])
        stats.append({"target": target_name, "technology": "wind total", "week": w,
                      "hours_below_measured": int((res < 0).sum()),
                      "gwh_below_measured": np.clip(-res, 0, None).sum() / 1e3,
                      "corr_residual_vs_obs_curtailment": np.corrcoef(res, curt[m])[0, 1],
                      "gwh_above_measured_in_curtailment_hours":
                          np.clip(res, 0, None)[curt[m] > 1000].sum() / 1e3})

pd.DataFrame(knots, columns=["target", "carrier", "x", "y"]).round(4).to_csv(OUT / "knots.csv", index=False)
stats = pd.DataFrame(stats).round(3)
stats.to_csv(OUT / "stats.csv", index=False)
print(pd.DataFrame(knots, columns=["target", "carrier", "x", "y"]).pivot_table(
    index=["carrier", "x"], columns="target", values="y").round(3).to_string())
print(stats.to_string(index=False))
