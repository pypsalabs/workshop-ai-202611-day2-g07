"""How sensitive is the offshore (and, for comparison, onshore) curve to the choices of the fit?

Run from the repo root (about 1 minute, fit only, no solve, writes only sensitivity/):
    pixi run python workshop/interchange/2026-12-11_wind-calibration/sensitivity_offshore.py

Variants: smoothness weight, knot placement, target (forecast / max(forecast, measured)), and
leave-one-week-out (fit on one training week, evaluate on the other: the closest thing to the test week
that the training data allow). Output: sensitivity/curves.csv, sensitivity/stats.csv, sensitivity.png/.pdf.
"""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pypsa

sys.path.insert(0, ".")
sys.path.insert(0, "workshop")
sys.path.insert(0, "workshop/plotstyle")
import studystyle as st  # noqa: E402
from calibration import relocate_offshore  # noqa: E402
from scipy.optimize import lsq_linear  # noqa: E402

from scripts.backcast.common import week_window  # noqa: E402

st.use()
HERE = Path(__file__).parent
OUT = HERE / "sensitivity"
OUT.mkdir(exist_ok=True)
DATA = Path("workshop/interchange/2026-12-11_wind-fit")
WEEKS = ["2025-01-06", "2025-06-23"]
WAKE = 0.8855
TECH = {
    "offwind": ("Wind offshore", {"default": [0, .15, .3, .5, .7, WAKE], "3 knots": [0, .4, .7, WAKE],
                                  "dense top": [0, .2, .4, .6, .75, .82, WAKE]}),
    "onwind": ("Wind onshore", {"default": [0, .1, .25, .45, .7, 1], "3 knots": [0, .3, .6, 1],
                                "dense top": [0, .15, .3, .45, .6, .75, .9, 1]}),
}

def fit(pmax, p_nom, b, knots, smooth):
    """Same fit as fit_wind.py: monotone piecewise-linear f, slope-change penalty `smooth`."""
    k = np.asarray(knots, dtype=float)
    A = np.einsum("tgk,g->tk", np.clip((pmax[..., None] - k[:-1]) / np.diff(k), 0, 1), p_nom)
    w = np.diff(k)
    D = np.zeros((len(w) - 1, len(w)))
    for i in range(len(w) - 1):
        D[i, i], D[i, i + 1] = -1 / w[i], 1 / w[i + 1]
    R = smooth * p_nom.sum() * np.sqrt(len(b)) * D
    x = lsq_linear(np.vstack([A, R]), np.concatenate([b, np.zeros(len(R))]), bounds=(0, 1)).x
    y = np.concatenate([[0.0], np.cumsum(x / max(1, x.sum()))])
    if k[-1] < 1:
        k, y = np.append(k, 1.0), np.append(y, y[-1])
    return k, y


n = pypsa.Network("resources/de-backcast-2025/networks/backcast_2025.nc")
relocate_offshore(n)
de = n.generators.bus.map(n.buses.country) == "DE"
hours = {w: n.snapshots[(n.snapshots >= s) & (n.snapshots < e)]
         for w, (s, e) in ((w, week_window(w, 2, "Europe/Berlin")[1:]) for w in WEEKS)}
fc = {w: pd.read_csv(DATA / f"forecast_wind_{w}.csv", index_col=0, parse_dates=True).reindex(h)
      for w, h in hours.items()}
ms = {w: pd.read_csv(DATA / f"measured_generation_{w}.csv", index_col=0, parse_dates=True).reindex(h)
      for w, h in hours.items()}

curves, stats = [], []
for tech, (col, knot_sets) in TECH.items():
    g = n.generators.index[de & n.generators.carrier.str.startswith(tech)]
    p_nom = n.generators.p_nom[g].values
    P = {w: n.generators_t.p_max_pu.loc[h, g].values for w, h in hours.items()}
    nat = np.concatenate([P[w] @ p_nom for w in WEEKS]) / p_nom.sum()
    stats.append({"technology": tech, "variant": "share of hours with national CF > 0.8 (offshore: at cap)",
                  "value": float((nat > 0.8).mean())})
    variants = [("smooth 0", 0.0, "default", "forecast", WEEKS), ("smooth 0.01", 0.01, "default", "forecast", WEEKS),
                ("default (smooth 0.03)", 0.03, "default", "forecast", WEEKS),
                ("smooth 0.1", 0.1, "default", "forecast", WEEKS), ("smooth 1", 1.0, "default", "forecast", WEEKS),
                ("3 knots", 0.03, "3 knots", "forecast", WEEKS), ("dense top", 0.03, "dense top", "forecast", WEEKS),
                ("target max(fc, measured)", 0.03, "default", "max", WEEKS),
                ("fit on Jan only", 0.03, "default", "forecast", ["2025-01-06"]),
                ("fit on Jun only", 0.03, "default", "forecast", ["2025-06-23"])]
    for name, smooth, ks, target, fit_weeks in variants:
        tgt = {w: (fc[w][col].values if target == "forecast" else np.maximum(fc[w][col].values, ms[w][col].values))
               for w in WEEKS}
        x, y = fit(np.vstack([P[w] for w in fit_weeks]), p_nom, np.concatenate([tgt[w] for w in fit_weeks]),
                   knot_sets[ks], smooth)
        curves += [(tech, name, xi, yi) for xi, yi in zip(x, y)]
        row = {"technology": tech, "variant": name, "f_at_0.5": np.interp(0.5, x, y),
               "f_at_cap": np.interp(WAKE if tech == "offwind" else 1.0, x, y)}
        for w in WEEKS:  # evaluated against the forecast in every week
            after = np.interp(P[w], x, y) @ p_nom
            b = fc[w][col].values
            tag = "Jan" if w.endswith("01-06") else "Jun"
            row[f"{tag}_gwh"] = after.sum() / 1e3
            row[f"{tag}_forecast_gwh"] = b.sum() / 1e3
            row[f"{tag}_rmse_gw"] = np.sqrt(np.mean((after - b) ** 2)) / 1e3
            row[f"{tag}_in_sample"] = w in fit_weeks
        stats.append(row)

curves = pd.DataFrame(curves, columns=["technology", "variant", "x", "y"])
curves.round(4).to_csv(OUT / "curves.csv", index=False)
stats = pd.DataFrame(stats)
stats.round(3).to_csv(OUT / "stats.csv", index=False)
pd.set_option("display.width", 250)
print(stats.round(3).to_string(index=False))

# figure: all variants per technology, default in blue, others grey, leave-one-week-out in ink
fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.4))
for ax, tech in zip(axes, ["onwind", "offwind"]):
    xx = np.linspace(0, 1, 201)
    for name, c in curves[curves.technology == tech].groupby("variant", sort=False):
        loo = name.startswith("fit on")
        color = st.BLUE if name.startswith("default") else (st.TEXT if loo else st.NEUTRAL)
        ax.plot(xx, np.interp(xx, c.x, c.y), color=color, lw=1.8 if color == st.BLUE else 1.0,
                ls="--" if loo else "-", zorder=3 if color != st.NEUTRAL else 2)
        if loo:
            up = "Jan" in name  # nudge the two end labels apart
            ax.annotate(name.replace("fit on ", ""), (1, np.interp(1, c.x, c.y)), xytext=(3, 4 if up else -4),
                        textcoords="offset points", va="bottom" if up else "top", fontsize=7, color=st.TEXT)
    ax.plot(xx, xx, color=st.GRID, lw=0.8)
    ax.set_xlim(0, 1), ax.set_ylim(0, 1)
    ax.set_title("Onshore wind" if tech == "onwind" else "Offshore wind", loc="left", fontsize=9)
    ax.set_xlabel("Model availability p_max_pu", fontsize=7.5)
st.legend_squares(axes[0], [(st.BLUE, "used (forecast, smoothing 0.03)"),
                            (st.NEUTRAL, "other smoothing, knots, target"),
                            (st.TEXT, "fitted on one week only (dashed)")], loc="upper left", fontsize=7)
fig.suptitle("Sensitivity of the wind availability curves to the choices of the fit, capacity factor",
             x=0.01, ha="left", fontweight="bold", fontsize=10)
fig.savefig(HERE / "sensitivity.png", dpi=300)
fig.savefig(HERE / "sensitivity.pdf")
