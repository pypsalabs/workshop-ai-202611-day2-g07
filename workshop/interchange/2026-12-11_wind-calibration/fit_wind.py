"""M2: fit one availability curve per wind technology (and season), f_on and f_off, to the TSO forecast.

Run from the repo root (about 2 minutes; --compare about 5):
    pixi run python workshop/interchange/2026-12-11_wind-calibration/fit_wind.py [--mode M] [--compare]

Settings in workshop/wind_fit.yaml: `mode` (robust | balanced | resolution) trades the resolution of the
curve (knots, smoothing, one curve or winter/summer) against robustness for an unknown week; `sample`
is the fit sample (year: 2025 without September, group decision 2026-12-11, option D; weeks: the two
training weeks). --mode overrides the file. --compare fits every preset, reports the leave-one-month-out
error of each and writes fit_modes.csv / fit_modes.png, without touching workshop/wind_calibration.csv.

Model: p_max_pu_cal[g,t] = f_s(p_max_pu[g,t]) for every German onwind / offwind generator, s the season
of hour t (one season "all" unless the preset is seasonal). f is monotone piecewise-linear on fixed
knots, f(0) = 0, f <= 1; the unknowns are the non-negative rises per segment, solved with
scipy.optimize.lsq_linear so that sum_g p_nom_g f(p_max_pu[g,t]) matches the forecast (least squares),
plus a penalty `smooth` on changes of slope so that f has no plateaus.

Out-of-sample check, whatever the mode: leave-one-month-out (fit without month m, evaluate on m), and the
two-week balanced curve evaluated on every month, as estimates of the error for an unknown week.

Inputs (no observed outcome of the test week; nothing from September):
  p_max_pu, p_nom  resources/de-backcast-2025/networks/backcast_2025.nc, the network solve_week reads
                   *before* calibrate(); offshore p_nom relocated with calibration.relocate_offshore
  target           TSO day-ahead wind forecast (Energy-Charts, before curtailment),
                   forecast_wind_2025_without_september.csv (fetch_forecast_2025.py)
Measured output and observed TSO curtailment of the training weeks are only plotted, not fitted.

Writes workshop/wind_calibration.csv (carrier, season, months, x, y; read by calibrate()), fit_stats.csv
(training weeks), fit_months.csv (per month), fit_hourly.csv and figures (PNG 300 dpi + PDF) here.
"""

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.dates as mdates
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

from scripts.backcast.common import week_window  # noqa: E402

st.use()
HERE = Path(__file__).parent
DATA = Path("workshop/interchange/2026-12-11_wind-fit")
OBS = Path("data/backcast/observed")
NETWORK = "resources/de-backcast-2025/networks/backcast_2025.nc"
YEAR_FORECAST = HERE / "forecast_wind_2025_without_september.csv"
CURVES_CSV = Path("workshop/wind_calibration.csv")
CFG = yaml.safe_load(open("workshop/wind_fit.yaml"))
WEEKS = {"2025-01-06": "6 to 12 January 2025", "2025-06-23": "23 to 29 June 2025"}
TZ, LEAD_IN = "Europe/Berlin", 2
TECH = {"onwind": ("onwind", "Wind onshore"), "offwind": ("offwind", "Wind offshore")}
LABEL = {"onwind": "Onshore wind", "offwind": "Offshore wind"}

ap = argparse.ArgumentParser()
ap.add_argument("--mode", default=CFG["mode"], choices=list(CFG["presets"]))
ap.add_argument("--compare", action="store_true")
ARGS = ap.parse_args()
SAMPLE = CFG["sample"]
assert SAMPLE in ("year", "weeks")


def seasons(preset, tech):
    """season name -> months; one season 'all' unless the preset is seasonal for this technology."""
    return dict(CFG["seasons"]) if preset["seasonal"][tech] else {"all": list(range(1, 13))}


def basis(pmax, p_nom, knots):
    """National MW per unit rise of each segment, hours x segments (chunked to save memory)."""
    k = np.asarray(knots)
    out = np.empty((len(pmax), len(k) - 1))
    for i in range(0, len(pmax), 1000):
        out[i:i + 1000] = np.einsum("tgk,g->tk", np.clip((pmax[i:i + 1000, :, None] - k[:-1]) / np.diff(k), 0, 1),
                                    p_nom)
    return out


def solve(A, b, knots, p_nom_total, smooth):
    """Rises >= 0 per segment, least squares plus slope-change penalty. SMOOTH = 1 weighs a slope change of
    1 like a national error of the full capacity in every hour; relative weight independent of hours."""
    w = np.diff(knots)
    D = np.zeros((len(w) - 1, len(w)))
    for i in range(len(w) - 1):
        D[i, i], D[i, i + 1] = -1 / w[i], 1 / w[i + 1]
    R = smooth * p_nom_total * np.sqrt(len(b)) * D
    rises = lsq_linear(np.vstack([A, R]), np.concatenate([b, np.zeros(len(R))]), bounds=(0, 1)).x
    if rises.sum() > 1:  # f <= 1
        rises = rises / rises.sum()
    x, y = np.array(knots, dtype=float), np.concatenate([[0.0], np.cumsum(rises)])
    if x[-1] < 1:  # offshore p_max_pu never exceeds the wake factor; keep f flat up to 1
        x, y = np.append(x, 1.0), np.append(y, y[-1])
    return x, y


def fit_curves(A, b, month, rows, preset, tech, p_nom_total):
    """{season: (months, x, y)} fitted on `rows` (bool mask over hours)."""
    out = {}
    for s, ms in seasons(preset, tech).items():
        sel = rows & np.isin(month, ms)
        out[s] = (ms, *solve(A[sel], b[sel], preset["knots"][tech], p_nom_total, preset["smooth"]))
    return out


def national(P, month, p_nom, curves):
    """National available MW per hour after applying the seasonal curves."""
    y = np.empty(len(P))
    for ms, cx, cy in curves.values():
        sel = np.isin(month, ms)
        y[sel] = np.interp(P[sel], cx, cy) @ p_nom
    return y


n = pypsa.Network(NETWORK)
relocate_offshore(n)
de = n.generators.bus.map(n.buses.country) == "DE"

year_fc = pd.read_csv(YEAR_FORECAST, index_col=0, parse_dates=True)
ysns = n.snapshots[n.snapshots.isin(year_fc.index)]
year_fc = year_fc.reindex(ysns)
assert not year_fc.isna().any().any(), "forecast has gaps"
assert not (ysns.month == 9).any(), "September must not be in the sample"
month = ysns.month.values

hours, measured, curt = [], {}, []
for week in WEEKS:
    _, s, e = week_window(week, LEAD_IN, TZ)
    h = n.snapshots[(n.snapshots >= s) & (n.snapshots < e)]
    hours.append(h)
    ms = pd.read_csv(DATA / f"measured_generation_{week}.csv", index_col=0, parse_dates=True).reindex(h)
    old = pd.read_csv(DATA / f"forecast_wind_{week}.csv", index_col=0, parse_dates=True).reindex(h)
    assert np.allclose(old[["Wind onshore", "Wind offshore"]], year_fc.loc[h], atol=1.0), week
    curt.append(pd.read_csv(OBS / f"{week}.csv", index_col=0, parse_dates=True).curtailment_mw.reindex(h))
    for tech, (_, col) in TECH.items():
        measured.setdefault(tech, []).append(ms[col])
sns = hours[0].append(hours[1])
in_weeks = ysns.isin(sns)
measured = {k: pd.concat(v) for k, v in measured.items()}
curt = pd.concat(curt)
fit_rows = np.ones(len(ysns), bool) if SAMPLE == "year" else in_weeks

GEN, P_ALL = {}, {}
for tech, (prefix, _) in TECH.items():
    g = n.generators.index[de & n.generators.carrier.str.startswith(prefix)]
    GEN[tech] = (g, n.generators.p_nom[g].values)
    P_ALL[tech] = n.generators_t.p_max_pu.loc[ysns, g].values


def evaluate(mode):
    """Fit `mode` on the sample; per month: in-sample and leave-one-month-out error. Returns curves, rows."""
    preset = CFG["presets"][mode]
    curves, rows = {}, []
    for tech, (_, col) in TECH.items():
        _, p_nom = GEN[tech]
        P, b = P_ALL[tech], year_fc[col].values
        A = basis(P, p_nom, preset["knots"][tech])
        curves[tech] = fit_curves(A, b, month, fit_rows, preset, tech, p_nom.sum())
        used = national(P, month, p_nom, curves[tech])
        for mo in np.unique(month):
            m = month == mo
            lomo = fit_curves(A, b, month, fit_rows & ~m, preset, tech, p_nom.sum())
            lomo_y = national(P[m], month[m], p_nom, lomo)
            rows.append({"mode": mode, "technology": tech, "month": int(mo), "forecast_gwh": b[m].sum() / 1e3,
                         "used_error_pct": 100 * (used[m].sum() / b[m].sum() - 1),
                         "used_rmse_gw": np.sqrt(np.mean((used[m] - b[m]) ** 2)) / 1e3,
                         "leave_month_out_error_pct": 100 * (lomo_y.sum() / b[m].sum() - 1),
                         "leave_month_out_rmse_gw": np.sqrt(np.mean((lomo_y - b[m]) ** 2)) / 1e3})
    return curves, pd.DataFrame(rows)


def summarise(df):
    return df.groupby(["mode", "technology"], sort=False).agg(
        mean_abs_error_pct=("leave_month_out_error_pct", lambda v: v.abs().mean()),
        max_abs_error_pct=("leave_month_out_error_pct", lambda v: v.abs().max()),
        mean_rmse_gw=("leave_month_out_rmse_gw", "mean"),
        in_sample_mean_abs_error_pct=("used_error_pct", lambda v: v.abs().mean()),
        in_sample_mean_rmse_gw=("used_rmse_gw", "mean")).round(2)


def save(fig, name):
    fig.savefig(HERE / f"{name}.png", dpi=300)
    fig.savefig(HERE / f"{name}.pdf")
    plt.close(fig)


if ARGS.compare:
    res = pd.concat([evaluate(m)[1] for m in CFG["presets"]])
    res.round(3).to_csv(HERE / "fit_modes.csv", index=False)
    summ = summarise(res)
    summ.to_csv(HERE / "fit_modes_summary.csv")
    print(f"sample: {SAMPLE}; leave-one-month-out error per mode (lower is better out of sample)")
    print(summ.to_string())
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.4), sharey=True)
    shade = {"robust": st.NEUTRAL, "balanced": st.BLUE, "resolution": st.TEXT}
    for ax, tech in zip(axes, TECH):
        ax.axhline(0, color=st.TEXT, lw=0.6)
        for mode in CFG["presets"]:
            mt = res[(res["mode"] == mode) & (res.technology == tech)]
            xm = np.arange(len(mt))
            ax.plot(xm, mt.leave_month_out_error_pct, color=shade.get(mode, st.FAINT), lw=1.3, marker="o", ms=3.5,
                    mew=0, ls="--" if mode == "resolution" else "-",
                    label=f"{mode} (mean |error| {summ.loc[(mode, tech), 'mean_abs_error_pct']:.1f} %)")
        ax.set_xticks(xm, [pd.Timestamp(2025, mo, 1).strftime("%b") for mo in mt.month], fontsize=7)
        ax.set_title(LABEL[tech], loc="left", fontsize=9)
        ax.legend(loc="lower left", frameon=False, fontsize=6.5)
    fig.suptitle("Out-of-sample error of the wind curves per fit mode, Germany 2025, % of forecast",
                 x=0.01, ha="left", fontweight="bold", fontsize=10)
    fig.supxlabel("Leave-one-month-out: each month evaluated with curves fitted without it. September is not "
                  "in the data.", x=0.01, ha="left", fontsize=7, color=st.FAINT)
    save(fig, "fit_modes")
    sys.exit()

MODE = ARGS.mode
curves, months = evaluate(MODE)
# reference: the balanced curve fitted on the two training weeks only (commit e72c58c)
ref = {}
for tech, (_, col) in TECH.items():
    _, p_nom = GEN[tech]
    pre = {**CFG["presets"]["balanced"], "seasonal": {t: False for t in TECH}}  # as in M2.2
    A = basis(P_ALL[tech], p_nom, pre["knots"][tech])
    ref[tech] = fit_curves(A, year_fc[col].values, month, in_weeks, pre, tech, p_nom.sum())
    ref_y = national(P_ALL[tech], month, p_nom, ref[tech])
    b = year_fc[col].values
    for mo in np.unique(month):
        m = month == mo
        i = months.index[(months.technology == tech) & (months.month == mo)]
        months.loc[i, "two_week_curve_error_pct"] = 100 * (ref_y[m].sum() / b[m].sum() - 1)
        months.loc[i, "two_week_curve_rmse_gw"] = np.sqrt(np.mean((ref_y[m] - b[m]) ** 2)) / 1e3

rows = [(tech, s, " ".join(map(str, ms)), xi, yi) for tech, cs in curves.items()
        for s, (ms, cx, cy) in cs.items() for xi, yi in zip(cx, cy)]
pd.DataFrame(rows, columns=["carrier", "season", "months", "x", "y"]).round(4).to_csv(CURVES_CSV, index=False)

stats, hourly = [], {"observed_curtailment_mw": curt}
smonth = sns.month.values
for tech, (_, col) in TECH.items():
    g, p_nom = GEN[tech]
    Pw = n.generators_t.p_max_pu.loc[sns, g].values
    bw = year_fc.loc[sns, col].values
    before, after = Pw @ p_nom, national(Pw, smonth, p_nom, curves[tech])
    hourly |= {f"{tech}_model_before_mw": before, f"{tech}_model_after_mw": after,
               f"{tech}_forecast_mw": bw, f"{tech}_measured_mw": measured[tech].values}
    for week, idx in zip(WEEKS, hours):
        m = sns.isin(idx)
        stats.append({
            "technology": tech, "week": week, "mode": MODE, "sample": SAMPLE, "p_nom_mw": p_nom.sum(),
            "before_gwh": before[m].sum() / 1e3, "after_gwh": after[m].sum() / 1e3,
            "forecast_gwh": bw[m].sum() / 1e3, "measured_gwh": measured[tech].values[m].sum() / 1e3,
            "before_peak_gw": before[m].max() / 1e3, "after_peak_gw": after[m].max() / 1e3,
            "forecast_peak_gw": bw[m].max() / 1e3,
            "rmse_before_gw": np.sqrt(np.mean((before[m] - bw[m]) ** 2)) / 1e3,
            "rmse_after_gw": np.sqrt(np.mean((after[m] - bw[m]) ** 2)) / 1e3,
            "corr_after": np.corrcoef(after[m], bw[m])[0, 1],
            "hours_after_below_measured": int((after[m] < measured[tech].values[m]).sum()),
        })
stats = pd.DataFrame(stats)
stats.round(3).to_csv(HERE / "fit_stats.csv", index=False)
months.round(3).to_csv(HERE / "fit_months.csv", index=False)
hourly = pd.DataFrame(hourly, index=sns)
hourly.index.name = "time_utc"
hourly.round(3).to_csv(HERE / "fit_hourly.csv")
print(f"mode: {MODE}, sample: {SAMPLE}")
print(pd.read_csv(CURVES_CSV).to_string(index=False))
print(stats.round(2).T.to_string())
print(summarise(months).to_string())

# 1. the fitted curves, with the hourly national points of the sample ----------------------------------
fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.4))
for ax, tech in zip(axes, TECH):
    _, p_nom = GEN[tech]
    b = year_fc[TECH[tech][1]].values
    ax.scatter((P_ALL[tech] @ p_nom)[fit_rows] / p_nom.sum(), b[fit_rows] / p_nom.sum(), s=3, color=st.TEXT,
               alpha=0.12, lw=0, label="hourly: national model CF vs forecast CF")
    xx = np.linspace(0, 1, 201)
    ax.plot(xx, xx, color=st.GRID, lw=0.8)
    _, rx, ry = ref[tech]["all"]
    ax.plot(xx, np.interp(xx, rx, ry), color=st.NEUTRAL, lw=1.4, label="balanced, fitted on the two weeks")
    for s, (ms, cx, cy) in curves[tech].items():
        ls = "--" if s == "summer" else "-"
        ax.plot(xx, np.interp(xx, cx, cy), color=st.BLUE, lw=1.8, ls=ls,
                label=f"used: {MODE}" + ("" if s == "all" else f", {s}"))
        ax.plot(cx, cy, "o", color=st.BLUE, ms=3.5, mew=0)
    ax.set_xlim(0, 1), ax.set_ylim(0, 1)
    ax.set_xlabel("Model availability p_max_pu (per cell; national CF for the dots)", fontsize=7.5)
    ax.set_title(LABEL[tech], loc="left", fontsize=9)
axes[0].legend(loc="upper left", frameon=False, fontsize=6.5)
fig.suptitle("Wind availability curves for Germany, fitted to the TSO day-ahead forecast, capacity factor",
             x=0.01, ha="left", fontweight="bold", fontsize=10)
save(fig, "fit_curves")

# 1b. error per month: an estimate of the error for an unknown week ---------------------------------------
fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.4), sharey=True)
for ax, tech in zip(axes, TECH):
    mt = months[months.technology == tech]
    xm = np.arange(len(mt))
    ax.axhline(0, color=st.TEXT, lw=0.6)
    ax.plot(xm, mt.two_week_curve_error_pct, color=st.NEUTRAL, lw=1.2, marker="o", ms=4, mew=0,
            label="balanced, fitted on the two training weeks")
    ax.plot(xm, mt.leave_month_out_error_pct, color=st.BLUE, lw=1.4, marker="o", ms=4, mew=0,
            label=f"{MODE}, fitted on 2025 without this month (and Sep)")
    ax.set_xticks(xm, [pd.Timestamp(2025, mo, 1).strftime("%b") for mo in mt.month], fontsize=7)
    ax.set_title(LABEL[tech], loc="left", fontsize=9)
axes[0].legend(loc="lower left", frameon=False, fontsize=6.5)
fig.suptitle("Monthly wind availability in Germany after calibration vs TSO forecast, error in %",
             x=0.01, ha="left", fontweight="bold", fontsize=10)
fig.supxlabel("Out of sample for every month except January and June (two-week curve). September is not "
              "in the data.", x=0.01, ha="left", fontsize=7, color=st.FAINT)
save(fig, "fit_months")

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
