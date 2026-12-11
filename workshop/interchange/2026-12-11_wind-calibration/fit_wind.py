"""M2.2: fit one availability curve per wind technology, f_on and f_off, to the TSO day-ahead forecast.

Run from the repo root (about 1 minute):
    pixi run python workshop/interchange/2026-12-11_wind-calibration/fit_wind.py

Model: p_max_pu_cal[g,t] = f(p_max_pu[g,t]) for every German onwind / offwind generator. f is monotone
piecewise-linear on fixed knots, f(0) = 0, f <= 1; the unknowns are the non-negative rises of f per
segment, solved with scipy.optimize.lsq_linear so that the national available output
sum_g p_nom_g f(p_max_pu[g,t]) matches the forecast in the least-squares sense, plus a small penalty on
changes of slope (SMOOTH, optional first argument, default 0.03) so that f has no plateaus.

Inputs (no observed outcome of the test week; nothing from September):
  p_max_pu, p_nom  resources/de-backcast-2025/networks/backcast_2025.nc, i.e. the network solve_week reads
                   *before* calibrate(); offshore p_nom relocated with calibration.relocate_offshore
  target           TSO day-ahead wind forecast (Energy-Charts, before curtailment),
                   ../2026-12-11_wind-fit/forecast_wind_<monday>.csv
  sample           scored hours of both training weeks (2 x 168 h)
Measured output and observed TSO curtailment are only plotted, not fitted.

Writes workshop/wind_calibration.csv (carrier, x, y; read by calibrate()), fit_stats.csv,
fit_hourly.csv and three figures (PNG 300 dpi + PDF) into this folder.
"""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import pypsa
from scipy.optimize import lsq_linear

sys.path.insert(0, ".")
sys.path.insert(0, "workshop")
sys.path.insert(0, "workshop/plotstyle")
import studystyle as st  # noqa: E402
from calibration import relocate_offshore  # noqa: E402

from scripts.backcast.common import week_window  # noqa: E402

st.use()
HERE = Path(__file__).parent
DATA = Path("workshop/interchange/2026-12-11_wind-fit")
OBS = Path("data/backcast/observed")
NETWORK = "resources/de-backcast-2025/networks/backcast_2025.nc"
WEEKS = {"2025-01-06": "6 to 12 January 2025", "2025-06-23": "23 to 29 June 2025"}
TZ, LEAD_IN = "Europe/Berlin", 2
WAKE = 0.8855  # PyPSA-Eur's flat offshore wake factor: offshore p_max_pu never exceeds it
TECH = {  # name -> (carrier prefix, forecast column, knots of f, colour)
    "onwind": ("onwind", "Wind onshore", [0.0, 0.1, 0.25, 0.45, 0.7, 1.0], st.GROUPS["Onshore wind"]),
    "offwind": ("offwind", "Wind offshore", [0.0, 0.15, 0.3, 0.5, 0.7, WAKE], st.GROUPS["Offshore wind"]),
}
LABEL = {"onwind": "Onshore wind", "offwind": "Offshore wind"}


SMOOTH = float(sys.argv[1]) if len(sys.argv) > 1 else 0.03  # weight of the slope-change penalty


def smoothness_rows(knots, p_nom_total, hours):
    """Penalty rows on the change of slope between neighbouring segments (rises are the unknowns).

    Scaled so that SMOOTH = 1 weighs a slope change of 1 like a national error of the full fleet
    capacity spread evenly over all hours; a fleet power curve has no plateaus or kinks."""
    w = np.diff(knots)
    D = np.zeros((len(w) - 1, len(w)))
    for i in range(len(w) - 1):
        D[i, i], D[i, i + 1] = -1 / w[i], 1 / w[i + 1]
    return SMOOTH * p_nom_total * np.sqrt(hours) * D


def ramps(x, knots):
    """Basis of a monotone piecewise-linear f with f(0)=0: column k rises 0 -> 1 over segment k."""
    k = np.asarray(knots)
    return np.clip((x[..., None] - k[:-1]) / np.diff(k), 0.0, 1.0)


n = pypsa.Network(NETWORK)
relocate_offshore(n)
de = n.generators.bus.map(n.buses.country) == "DE"

hours, target, measured, curt = [], {}, {}, []
for week in WEEKS:
    _, s, e = week_window(week, LEAD_IN, TZ)
    sns = n.snapshots[(n.snapshots >= s) & (n.snapshots < e)]
    hours.append(sns)
    fc = pd.read_csv(DATA / f"forecast_wind_{week}.csv", index_col=0, parse_dates=True).reindex(sns)
    ms = pd.read_csv(DATA / f"measured_generation_{week}.csv", index_col=0, parse_dates=True).reindex(sns)
    curt.append(pd.read_csv(OBS / f"{week}.csv", index_col=0, parse_dates=True).curtailment_mw.reindex(sns))
    for tech, (_, col, _, _) in TECH.items():
        target.setdefault(tech, []).append(fc[col])
        measured.setdefault(tech, []).append(ms[col])
sns = hours[0].append(hours[1])
target = {k: pd.concat(v) for k, v in target.items()}
measured = {k: pd.concat(v) for k, v in measured.items()}
curt = pd.concat(curt)
assert not any(v.isna().any() for v in target.values()), "forecast has gaps in the scored hours"

knots_rows, stats, hourly, curves = [], [], {"observed_curtailment_mw": curt}, {}
for tech, (prefix, _, knots, _) in TECH.items():
    g = n.generators.index[de & n.generators.carrier.str.startswith(prefix)]
    p_nom = n.generators.p_nom[g].values
    pmax = n.generators_t.p_max_pu.loc[sns, g].values  # (hours, generators)
    A = np.einsum("tgk,g->tk", ramps(pmax, knots), p_nom)  # national MW per unit rise of each segment
    b = target[tech].values
    R = smoothness_rows(knots, p_nom.sum(), len(b))
    sol = lsq_linear(np.vstack([A, R]), np.concatenate([b, np.zeros(len(R))]), bounds=(0, 1))
    rises = sol.x
    if rises.sum() > 1:  # f <= 1: rescale (not hit with these data, checked below)
        rises = rises / rises.sum()
    y = np.concatenate([[0.0], np.cumsum(rises)])
    x = np.array(knots)
    if tech == "offwind":  # p_max_pu never exceeds the wake factor; keep f flat up to 1
        x, y = np.append(x, 1.0), np.append(y, y[-1])
    curves[tech] = (x, y)
    knots_rows += [(tech, xi, yi) for xi, yi in zip(x, y)]

    before = pmax @ p_nom
    after = np.interp(pmax, x, y) @ p_nom
    hourly |= {f"{tech}_model_before_mw": before, f"{tech}_model_after_mw": after,
               f"{tech}_forecast_mw": b, f"{tech}_measured_mw": measured[tech].values,
               f"{tech}_cf_before": before / p_nom.sum()}
    for week, idx in zip(WEEKS, hours):
        m = sns.isin(idx)
        stats.append({
            "technology": tech, "week": week, "p_nom_mw": p_nom.sum(),
            "before_gwh": before[m].sum() / 1e3, "after_gwh": after[m].sum() / 1e3,
            "forecast_gwh": b[m].sum() / 1e3, "measured_gwh": measured[tech].values[m].sum() / 1e3,
            "before_peak_gw": before[m].max() / 1e3, "after_peak_gw": after[m].max() / 1e3,
            "forecast_peak_gw": b[m].max() / 1e3,
            "rmse_before_gw": np.sqrt(np.mean((before[m] - b[m]) ** 2)) / 1e3,
            "rmse_after_gw": np.sqrt(np.mean((after[m] - b[m]) ** 2)) / 1e3,
            "corr_after": np.corrcoef(after[m], b[m])[0, 1],
            "hours_after_below_measured": int((after[m] < measured[tech].values[m]).sum()),
        })

pd.DataFrame(knots_rows, columns=["carrier", "x", "y"]).round(4).to_csv("workshop/wind_calibration.csv",
                                                                         index=False)
stats = pd.DataFrame(stats)
stats.round(3).to_csv(HERE / "fit_stats.csv", index=False)
hourly = pd.DataFrame(hourly, index=sns)
hourly.index.name = "time_utc"
hourly.round(3).to_csv(HERE / "fit_hourly.csv")
print(pd.read_csv("workshop/wind_calibration.csv").to_string(index=False))
print(stats.round(2).T.to_string())


def save(fig, name):
    fig.savefig(HERE / f"{name}.png", dpi=300)
    fig.savefig(HERE / f"{name}.pdf")
    plt.close(fig)


# 1. the fitted curves, with the hourly national points they were fitted to ---------------------------
fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.4))
for ax, (tech, (_, _, _, color)) in zip(axes, TECH.items()):
    x, y = curves[tech]
    p_nom = stats[stats.technology == tech].p_nom_mw.iloc[0]
    ax.scatter(hourly[f"{tech}_cf_before"], hourly[f"{tech}_forecast_mw"] / p_nom, s=7, color=st.TEXT,
               alpha=0.35, lw=0, label="hourly: national model CF vs forecast CF")
    xx = np.linspace(0, 1, 201)
    ax.plot(xx, xx, color=st.NEUTRAL, lw=1, label="no change")
    ax.plot(xx, np.interp(xx, x, y), color=st.BLUE, lw=1.8, label="fitted curve f")
    ax.plot(x, y, "o", color=st.BLUE, ms=4, mew=0)
    ax.set_xlim(0, 1), ax.set_ylim(0, 1)
    ax.set_xlabel("Model availability p_max_pu (per cell; national CF for the dots)", fontsize=7.5)
    ax.set_title(LABEL[tech], loc="left", fontsize=9)
axes[0].legend(loc="upper left", frameon=False, fontsize=7)
fig.suptitle("Wind availability curves for Germany, fitted to the TSO day-ahead forecast, capacity factor",
             x=0.01, ha="left", fontweight="bold", fontsize=10)
save(fig, "fit_curves")

# 2. hourly national availability before and after, with forecast and measured -----------------------
fig, axes = plt.subplots(2, 2, figsize=(7.6, 4.8), sharey="col")
for r, (week, label) in enumerate(WEEKS.items()):
    m = sns.isin(hours[r])
    t = sns[m].tz_localize("UTC").tz_convert(TZ).tz_localize(None)
    for c, tech in enumerate(TECH):
        ax = axes[r, c]
        ax.plot(t, hourly[f"{tech}_model_before_mw"][m] / 1e3, color=st.NEUTRAL, lw=1.2, label="model before")
        ax.plot(t, hourly[f"{tech}_measured_mw"][m] / 1e3, color=st.TEXT, lw=0.8, ls=":",
                label="measured output (after curtailment)")
        ax.plot(t, hourly[f"{tech}_forecast_mw"][m] / 1e3, color=st.TEXT, lw=1.1, label="TSO day-ahead forecast")
        ax.plot(t, hourly[f"{tech}_model_after_mw"][m] / 1e3, color=st.BLUE, lw=1.4, label="model after")
        ax.xaxis.set_major_locator(mdates.DayLocator())
        ax.xaxis.set_major_formatter(mdates.DateFormatter("%a"))
        ax.tick_params(axis="x", labelsize=7)
        ax.set_title(f"{LABEL[tech]}, {label}", loc="left", fontsize=8.5)
axes[0, 0].legend(loc="upper right", frameon=False, fontsize=6.5)
fig.suptitle("Available wind power in Germany before and after calibration, GW", x=0.01, ha="left",
             fontweight="bold", fontsize=10)
save(fig, "fit_hourly")

# 3. residual: calibrated availability minus measured output, with observed TSO curtailment -----------
fig, axes = plt.subplots(2, 1, figsize=(7.2, 4.6), sharey=True)
for ax, (r, (week, label)) in zip(axes, enumerate(WEEKS.items())):
    m = sns.isin(hours[r])
    t = sns[m].tz_localize("UTC").tz_convert(TZ).tz_localize(None)
    res = sum(hourly[f"{k}_model_after_mw"][m] - hourly[f"{k}_measured_mw"][m] for k in TECH) / 1e3
    ax.fill_between(t, 0, curt[m] / 1e3, color=st.NEUTRAL, lw=0, step="mid",
                    label="observed TSO curtailment (wind + solar)")
    ax.plot(t, res, color=st.BLUE, lw=1.2, label="model after minus measured output, wind")
    ax.axhline(0, color=st.TEXT, lw=0.6)
    ax.xaxis.set_major_locator(mdates.DayLocator())
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %d"))
    ax.tick_params(axis="x", labelsize=7)
    ax.set_title(label, loc="left", fontsize=8.5)
    ax.annotate(f"correlation {np.corrcoef(res, curt[m])[0, 1]:.2f}", (0.99, 0.95), xycoords="axes fraction",
                ha="right", va="top", fontsize=7.5, color=st.TEXT)
axes[0].legend(loc="upper left", frameon=False, fontsize=7)
fig.suptitle("Calibrated wind availability minus measured output in Germany, GW", x=0.01, ha="left",
             fontweight="bold", fontsize=10)
save(fig, "fit_residual")
