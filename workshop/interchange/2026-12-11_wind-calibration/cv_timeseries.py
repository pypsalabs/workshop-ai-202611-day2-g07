"""Time-series cross-validation of wind-curve variants (fleet growth, smooth seasons), M2 follow-up.

Run from the repo root (about 2 minutes, fit only, no solve, does not touch workshop/wind_calibration.csv):
    pixi run python workshop/interchange/2026-12-11_wind-calibration/cv_timeseries.py

Every variant is fitted on hourly national series (least squares on the hourly TSO day-ahead forecast,
2025 without September) and judged on the *hourly* series of each held-out month (leave-one-month-out),
not on monthly energy:
  rmse_gw, mae_gw       hourly error
  bias_gw               mean error
  rmse_windy_gw         hourly error in the windiest quarter of hours (forecast CF, top 25 % of the year)
  duration_gw           mean |sorted model - sorted forecast|: shape of the duration curve (peakiness)
  corr                  hourly correlation
Curtailment is not used anywhere: it is an output of the market and grid runs.

Variants (knots and smoothing of the balanced preset in workshop/wind_fit.yaml):
  capacity  none | trend: available(t) scaled by installed capacity at hour t / model p_nom
            (Energy-Charts monthly installed capacity, interpolated linearly between month ends)
  seasons   none | step (Oct-Mar / Apr-Sep) | cosine: f_t = w(t) f_winter + (1 - w(t)) f_summer,
            w(t) = (1 + cos(2 pi (doy - 15) / 365)) / 2 (1 in mid-January, 0 in mid-July; mid-Sep 0.25)
Output: cv/ (per month and summary CSV), cv_timeseries.png/.pdf.
"""

import json
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pypsa
import yaml
from scipy.optimize import lsq_linear

sys.path.insert(0, ".")
sys.path.insert(0, "workshop")
sys.path.insert(0, "workshop/plotstyle")
import studystyle as st  # noqa: E402
from calibration import relocate_offshore  # noqa: E402

st.use()
HERE = Path(__file__).parent
OUT = HERE / "cv"
OUT.mkdir(exist_ok=True)
CFG = yaml.safe_load(open("workshop/wind_fit.yaml"))
PRE = CFG["presets"]["balanced"]
TECH = {"onwind": "Wind onshore", "offwind": "Wind offshore"}
EC_COL = {"onwind": "Wind onshore", "offwind": "Wind offshore"}
LABEL = {"onwind": "Onshore wind", "offwind": "Offshore wind"}

n = pypsa.Network("resources/de-backcast-2025/networks/backcast_2025.nc")
relocate_offshore(n)
de = n.generators.bus.map(n.buses.country) == "DE"
fc = pd.read_csv(HERE / "forecast_wind_2025_without_september.csv", index_col=0, parse_dates=True)
sns = n.snapshots[n.snapshots.isin(fc.index)]
fc = fc.reindex(sns)
month = sns.month.values
assert not (month == 9).any()

# installed capacity per hour: Energy-Charts monthly values taken as month-end, linear in between
ec = json.load(open(HERE / "raw/installed/installed_monthly.json"))
cap = pd.DataFrame({c["name"]: c["data"] for c in ec["production_types"]}, index=ec["time"])
cap.index = pd.to_datetime(cap.index, format="%m.%Y") + pd.offsets.MonthEnd(0) + pd.Timedelta("23h")
cap = cap.loc["2024-12":"2025-12"]


def cap_factor(tech, p_nom_total, index):
    c = cap[EC_COL[tech]] * 1e3  # GW -> MW
    c = c.reindex(c.index.union(index)).interpolate("time").reindex(index)
    return (c / p_nom_total).values


def season_weights(kind, index):
    """List of component weight vectors (summing to 1 per hour)."""
    if kind == "none":
        return {"all": np.ones(len(index))}
    if kind == "step":
        w = np.isin(index.month, CFG["seasons"]["winter"]).astype(float)
    else:  # cosine
        w = (1 + np.cos(2 * np.pi * (index.dayofyear.values - 15) / 365)) / 2
    return {"winter": w, "summer": 1 - w}


def basis(P, p_nom, knots):
    k = np.asarray(knots)
    out = np.empty((len(P), len(k) - 1))
    for i in range(0, len(P), 1000):
        out[i:i + 1000] = np.einsum("tgk,g->tk", np.clip((P[i:i + 1000, :, None] - k[:-1]) / np.diff(k), 0, 1), p_nom)
    return out


def penalty(knots, p_nom_total, hours, smooth):
    w = np.diff(knots)
    D = np.zeros((len(w) - 1, len(w)))
    for i in range(len(w) - 1):
        D[i, i], D[i, i + 1] = -1 / w[i], 1 / w[i + 1]
    return smooth * p_nom_total * np.sqrt(hours) * D


def fit(A, b, comps, factor, rows, knots, p_nom_total):
    """Joint least squares over all components; returns rises per component."""
    blocks = [A[rows] * (factor[rows] * w[rows])[:, None] for w in comps.values()]
    X = np.hstack(blocks)
    R = penalty(knots, p_nom_total, rows.sum(), PRE["smooth"])
    Rb = np.kron(np.eye(len(blocks)), R)
    rises = lsq_linear(np.vstack([X, Rb]), np.concatenate([b[rows], np.zeros(len(Rb))]), bounds=(0, 1)).x
    k = A.shape[1]
    return [r / max(1, r.sum()) for r in rises.reshape(len(blocks), k)]


def predict(A, comps, factor, rows, rises):
    return sum(A[rows] @ r * w[rows] for r, w in zip(rises, comps.values())) * factor[rows]


VARIANTS = {  # name -> (capacity, seasons onwind, seasons offwind)
    "used now: offshore step seasons": ("none", "none", "step"),
    "no seasons": ("none", "none", "none"),
    "capacity trend": ("trend", "none", "step"),
    "offshore cosine seasons": ("none", "none", "cosine"),
    "capacity + offshore cosine": ("trend", "none", "cosine"),
    "capacity + cosine both": ("trend", "cosine", "cosine"),
}

rows_out = []
for tech, col in TECH.items():
    g = n.generators.index[de & n.generators.carrier.str.startswith(tech)]
    p_nom = n.generators.p_nom[g].values
    P = n.generators_t.p_max_pu.loc[sns, g].values
    knots = PRE["knots"][tech]
    A = basis(P, p_nom, knots)
    b = fc[col].values
    windy = b / p_nom.sum() >= np.quantile(b / p_nom.sum(), 0.75)
    for name, (capk, s_on, s_off) in VARIANTS.items():
        comps = season_weights(s_on if tech == "onwind" else s_off, sns)
        factor = cap_factor(tech, p_nom.sum(), sns) if capk == "trend" else np.ones(len(sns))
        for mo in np.unique(month):
            m = month == mo
            rises = fit(A, b, comps, factor, ~m, knots, p_nom.sum())
            y = predict(A, comps, factor, m, rises)
            e = y - b[m]
            rows_out.append({
                "technology": tech, "variant": name, "month": int(mo),
                "rmse_gw": np.sqrt(np.mean(e ** 2)) / 1e3, "mae_gw": np.mean(np.abs(e)) / 1e3,
                "bias_gw": e.mean() / 1e3,
                "rmse_windy_gw": np.sqrt(np.mean(e[windy[m]] ** 2)) / 1e3 if windy[m].any() else np.nan,
                "duration_gw": np.mean(np.abs(np.sort(y) - np.sort(b[m]))) / 1e3,
                "corr": np.corrcoef(y, b[m])[0, 1]})

res = pd.DataFrame(rows_out)
res.round(4).to_csv(OUT / "cv_months.csv", index=False)
metrics = ["rmse_gw", "mae_gw", "bias_gw", "rmse_windy_gw", "duration_gw", "corr"]
summ = res.groupby(["technology", "variant"], sort=False)[metrics].agg(
    lambda v: v.abs().mean() if v.name == "bias_gw" else v.mean())
summ = summ.rename(columns={"bias_gw": "abs_bias_gw"})
spread = res.groupby(["technology", "variant"], sort=False).rmse_gw.std().rename("rmse_month_std_gw")
near = (res[res.month.isin([8, 10])].groupby(["technology", "variant"], sort=False).rmse_gw.mean()
        .rename("rmse_aug_oct_gw"))
summ = pd.concat([summ, spread, near], axis=1).round(3)
summ.to_csv(OUT / "cv_summary.csv")
pd.set_option("display.width", 200)
print("leave-one-month-out, hourly metrics, mean over the 11 held-out months")
print(summ.to_string())

# figure: hourly RMSE per held-out month, per variant
fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.4))
colors = [st.NEUTRAL, st.FAINT, st.ORANGE, st.GREEN, st.BLUE, st.TEXT]
for ax, tech in zip(axes, TECH):
    for (name, c) in zip(VARIANTS, colors):
        d = res[(res.technology == tech) & (res.variant == name)]
        ax.plot(np.arange(len(d)), d.rmse_gw, color=c, lw=1.8 if c == st.BLUE else 1.0, marker="o", ms=3, mew=0,
                label=f"{name} ({summ.loc[(tech, name), 'rmse_gw']:.2f})")
    ax.set_xticks(np.arange(len(d)), [pd.Timestamp(2025, mo, 1).strftime("%b") for mo in d.month], fontsize=7)
    ax.set_ylim(bottom=0)
    ax.set_title(LABEL[tech], loc="left", fontsize=9)
    ax.legend(loc="lower left", frameon=False, fontsize=5.8)
fig.suptitle("Hourly error of wind availability in held-out months, Germany 2025, RMSE in GW",
             x=0.01, ha="left", fontweight="bold", fontsize=10)
fig.supxlabel("Leave-one-month-out against the TSO day-ahead forecast; mean over months in brackets. "
              "September is not in the data.", x=0.01, ha="left", fontsize=7, color=st.FAINT)
fig.savefig(HERE / "cv_timeseries.png", dpi=300)
fig.savefig(HERE / "cv_timeseries.pdf")
