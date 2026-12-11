"""Diagnostics of the market and grid runs of each training week against observed data (macro step M1).

Run from the repo root after every `backcast_all`:
    pixi run python workshop/interchange/2026-12-11_diagnostics/diagnostics.py [OUTDIR]
(OUTDIR defaults to this folder; later steps pass their own interchange folder so the M1 baseline stays.)

Reads only our own solved networks and the CSVs already fetched (no downloads). Scored hours only
(Monday 00:00 to Sunday 24:00 Berlin time). Writes per week into `<monday>/`:
  inputs, mix, curtailment, prices, borders_market, borders_grid, borders_weekly (.png 300 dpi, .pdf),
  diagnostics_<monday>.csv (hourly series)
and `summary.csv` (weekly totals per technology and border, both weeks).

Sign of every exchange: positive = import into Germany (as Energy-Charts).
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
from matplotlib.patches import Patch

sys.path.insert(0, ".")
sys.path.insert(0, "workshop/plotstyle")
import studystyle as st  # noqa: E402

from scripts.backcast.common import week_window  # noqa: E402
from scripts.backcast.compute_metrics import curtailment, zone_price  # noqa: E402

st.use()
HERE = Path(__file__).parent
# Optional first argument: output folder (default: this folder, i.e. the M1 baseline report).
DEST = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
RES = Path("results/de-backcast-2025/backcast/weeks")
OBS = Path("data/backcast/observed")
MEAS = Path("workshop/interchange/2026-12-11_wind-fit")
TZ, LEAD_IN, ZONE = "Europe/Berlin", 2, ["DE", "LU"]
WEEKS = {"2025-01-06": "6 to 12 January 2025", "2025-06-23": "23 to 29 June 2025"}
MODEL, INK = "#0072B2", st.TEXT
EXTRA = {"Net import": st.NEUTRAL, "Load shedding": st.VERMILLION, "Grid losses": "#e6e6e6"}

CURT_TECH = {  # technology -> carriers; sum over all = curtailment_carriers of the config
    "Onshore wind": ["onwind"],
    "Offshore wind": ["offwind-ac", "offwind-dc", "offwind-float"],
    "Solar": ["solar", "solar-hsat"],
}
NEIGHBOURS = {"AT": "Austria", "BE": "Belgium", "CH": "Switzerland", "CZ": "Czech Republic",
              "DK": "Denmark", "FR": "France", "LU": "Luxembourg", "NL": "Netherlands", "PL": "Poland",
              "NO": "Norway", "SE": "Sweden"}
NOT_MODELLED = ["NO", "SE"]
MEASURED_GROUP = {  # Energy-Charts public net generation -> plot group
    "Hydro Run-of-River": "Hydro", "Hydro water reservoir": "Hydro", "Biomass": "Biomass",
    "Waste": "Biomass", "Fossil brown coal / lignite": "Lignite", "Fossil hard coal": "Coal",
    "Fossil oil": "Oil", "Fossil gas": "Gas", "Fossil coal-derived gas": "Other", "Geothermal": "Other",
    "Others": "Other", "Wind offshore": "Offshore wind", "Wind onshore": "Onshore wind", "Solar": "Solar",
    "Hydro pumped storage": "Storage", "Hydro pumped storage consumption": "Storage",
}


# ---------------------------------------------------------------------------------- model helpers
def country_of(n, buses):
    return pd.Index(buses).map(n.buses.country)


def de_generation(n):
    """Dispatch in DE per carrier (generators + storage units, storage negative when charging), MW."""
    g = n.generators.index[country_of(n, n.generators.bus) == "DE"]
    gen = n.generators_t.p[g].T.groupby(n.generators.carrier[g]).sum().T
    s = n.storage_units.index[country_of(n, n.storage_units.bus) == "DE"]
    sto = n.storage_units_t.p[s].T.groupby(n.storage_units.carrier[s]).sum().T
    return pd.concat([gen, sto], axis=1)


def de_load(n):
    loads = n.loads.index[country_of(n, n.loads.bus) == "DE"]
    return n.loads_t.p[loads].sum(axis=1)


def border_imports(n, side):
    """Import into `side` (list of countries) per neighbour country, MW; branches inside `side` ignored."""
    parts = []
    for c in ("Line", "Link"):
        df, dyn = n.components[c].static, n.components[c].dynamic
        c0, c1 = country_of(n, df.bus0), country_of(n, df.bus1)
        into1 = df.index[~c0.isin(side) & c1.isin(side)]  # side at bus1: import = -p1
        into0 = df.index[c0.isin(side) & ~c1.isin(side)]  # side at bus0: import = -p0
        parts.append((-dyn.p1[into1]).T.groupby(c0[~c0.isin(side) & c1.isin(side)]).sum().T)
        parts.append((-dyn.p0[into0]).T.groupby(c1[c0.isin(side) & ~c1.isin(side)]).sum().T)
    out = pd.concat(parts, axis=1)
    return out.T.groupby(level=0).sum().T


def de_line_losses(n):
    """Losses of lines with both ends in DE, MW (the grid run models losses; cross-border losses fall
    on the neighbour side because imports are measured at the German end)."""
    inner = n.lines.index[(country_of(n, n.lines.bus0) == "DE") & (country_of(n, n.lines.bus1) == "DE")]
    return (n.lines_t.p0[inner] + n.lines_t.p1[inner]).sum(axis=1)


def available(n, carriers):
    g = n.generators.index[n.generators.carrier.isin(carriers) & (country_of(n, n.generators.bus) == "DE")]
    return (n.get_switchable_as_dense("Generator", "p_max_pu")[g] * n.generators.p_nom[g]).sum(axis=1)


# ---------------------------------------------------------------------------------- plot helpers
def local(index):
    return pd.DatetimeIndex(index).tz_localize("UTC").tz_convert(TZ)


def day_axis(ax, t):
    ax.xaxis.set_major_locator(mdates.DayLocator(tz=t.tz))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %d", tz=t.tz))
    ax.set_xlim(t[0], t[-1] + pd.Timedelta(hours=1))


def stack(ax, t, df):
    """Stacked areas of groups: positive parts upwards, negative parts downwards."""
    cols = [c for c in df.columns if (df[c].abs() > 1e-6).any()]
    pos, neg = df[cols].clip(lower=0), df[cols].clip(upper=0)
    colors = [st.GROUPS.get(c, EXTRA.get(c, st.NEUTRAL)) for c in cols]
    ax.stackplot(t, pos.T.values, colors=colors, linewidth=0)
    if (neg < 0).any().any():
        ax.stackplot(t, neg.T.values, colors=colors, linewidth=0)
    return cols


def note(ax, text):
    """Small note in the upper right corner inside the axes, on a white backing."""
    ax.text(0.99, 0.97, text, transform=ax.transAxes, ha="right", va="top", fontsize=7, color=st.TEXT,
            zorder=5, bbox=dict(facecolor="white", edgecolor="none", alpha=0.85, pad=1.5))


def save(fig, out, name):
    fig.savefig(out / f"{name}.png", dpi=300)
    fig.savefig(out / f"{name}.pdf")
    plt.close(fig)


# ---------------------------------------------------------------------------------- one week
def diagnose(week, label):
    out = DEST / week
    out.mkdir(parents=True, exist_ok=True)
    _, score_start, end = week_window(week, LEAD_IN, TZ)
    market = pypsa.Network(RES / week / "solved_market.nc")
    grid = pypsa.Network(RES / week / "solved_grid.nc")
    sns = grid.snapshots[(grid.snapshots >= score_start) & (grid.snapshots < end)]
    t = local(sns)
    read = lambda fn: pd.read_csv(fn, index_col="time_utc", parse_dates=True).reindex(sns)
    obs = read(OBS / f"{week}.csv")
    meas = read(MEAS / f"measured_generation_{week}.csv")
    cbet = read(HERE / f"crossborder_commercial_{week}.csv") * 1e3  # GW -> MW
    cbpf = read(HERE / f"crossborder_physical_{week}.csv") * 1e3
    rename = {v: k for k, v in NEIGHBOURS.items()}
    cbet, cbpf = cbet.rename(columns=rename), cbpf.rename(columns=rename)
    pred = pd.read_csv(RES / week / "predictions.csv", index_col="time_utc", parse_dates=True).loc[sns]
    metrics = pd.read_csv(RES / week / "metrics.csv").iloc[0]
    assert not meas.isna().any().any() and not cbet.isna().any().any() and not cbpf.isna().any().any()

    S = {}  # hourly series for the CSV, MW

    # --- 1. inputs ---------------------------------------------------------------------------
    load = de_load(grid).loc[sns]
    avail = pd.DataFrame({k: available(grid, v).loc[sns] for k, v in CURT_TECH.items()})
    resid = load - avail.sum(axis=1)
    S.update({"load_model": load, "load_observed": meas["Load"], "residual_load_model": resid,
              "residual_load_observed": meas["Residual load"]})
    S.update({f"available_{k}": v for k, v in avail.items()})
    measured_vre = {"Onshore wind": meas["Wind onshore"], "Offshore wind": meas["Wind offshore"],
                    "Solar": meas["Solar"]}
    S.update({f"measured_{k}": v for k, v in measured_vre.items()})

    fig, axes = plt.subplots(2, 2, figsize=(7.2, 5.0), sharex=True)
    ax = axes[0, 0]
    ax.plot(t, load / 1e3, color=MODEL, lw=1.3)
    ax.plot(t, resid / 1e3, color=MODEL, lw=0.9, ls="--")
    ax.plot(t, meas["Load"] / 1e3, color=INK, lw=0.8)
    ax.plot(t, meas["Residual load"] / 1e3, color=INK, lw=0.6, ls="--")
    ax.axhline(0, color=INK, lw=0.5)
    ax.set_title("Load and residual load, GW", loc="left")
    note(ax, "residual: model = load minus available wind and solar,\nobserved = load minus measured output")
    ax.legend(handles=[plt.Line2D([], [], color=MODEL, lw=1.3, label="model"),
                       plt.Line2D([], [], color=INK, lw=0.8, label="observed"),
                       plt.Line2D([], [], color="#666666", lw=0.8, ls="--", label="residual")],
              loc="lower left", ncols=3, frameon=False, fontsize=7)
    for ax, k in zip([axes[0, 1], axes[1, 0], axes[1, 1]], CURT_TECH):
        ax.fill_between(t, avail[k] / 1e3, color=st.GROUPS[k], lw=0)
        ax.plot(t, measured_vre[k] / 1e3, color=INK, lw=0.7)
        ax.set_title(f"{k} available (area) and measured (line), GW", loc="left", fontsize=8.5)
        note(ax, f"week {avail[k].sum() / 1e3:,.0f} vs {measured_vre[k].sum() / 1e3:,.0f} GWh")
        ax.set_ylim(bottom=0)
    for ax in axes.flat:
        lo, hi = ax.get_ylim()
        ax.set_ylim(lo, hi + 0.22 * (hi - lo))  # room for the note
        day_axis(ax, t)
    fig.suptitle(f"Germany, {label}: inputs of the model against measured data", x=0.01, ha="left",
                 fontweight="bold", fontsize=10)
    save(fig, out, "inputs")

    # --- 2. generation mix -------------------------------------------------------------------
    mixes, balance = {}, {}
    for v, n in (("market", market), ("grid", grid)):
        gen = de_generation(n).loc[sns]
        imp = border_imports(n, ["DE"]).loc[sns]  # DE alone (in the market run LU via copper links)
        losses = de_line_losses(n).loc[sns]
        balance[v] = gen.sum(axis=1) + imp.sum(axis=1) - de_load(n).loc[sns] - losses
        shed = gen.pop("load shedding") if "load shedding" in gen else 0
        m = st.by_group(gen.T).T
        m["Net import"] = imp.sum(axis=1)
        m["Load shedding"] = shed
        m["Grid losses"] = -losses
        mixes[v] = m
        S.update({f"gen_{v}_{c}": m[c] for c in m.columns})
    om = meas[list(MEASURED_GROUP)].T.groupby(MEASURED_GROUP).sum().T
    om = om[[g for g in st.GROUPS if g in om.columns]]
    om["Net import"] = meas["Cross border electricity trading"]
    mixes["observed"] = om
    S.update({f"gen_observed_{c}": om[c] for c in om.columns})

    fig, axes = plt.subplots(3, 1, figsize=(7.2, 7.6), sharex=True, sharey=True)
    titles = {"market": "Model, market run (DE+LU one zone, no limits inside)",
              "grid": "Model, grid run (all line limits)", "observed": "Observed (public net generation, Energy-Charts)"}
    for ax, (v, m) in zip(axes, mixes.items()):
        stack(ax, t, m / 1e3)
        ld = load if v != "observed" else meas["Load"]
        ax.plot(t, ld / 1e3, color=INK, lw=0.9)
        ax.axhline(0, color=INK, lw=0.5)
        ax.set_title(f"{titles[v]}, GW", loc="left", fontsize=9)
        day_axis(ax, t)
    groups = [g for g in [*st.GROUPS, "Net import", "Load shedding", "Grid losses"]
              if any(g in m.columns and (m[g].abs() > 1).any() for m in mixes.values())]
    handles = [Patch(facecolor=st.GROUPS.get(g, EXTRA.get(g, st.NEUTRAL)), label=g) for g in groups]
    handles.append(plt.Line2D([], [], color=INK, lw=0.9, label="Load"))
    axes[-1].legend(handles=handles, loc="upper center", bbox_to_anchor=(0.5, -0.14), ncols=8,
                    frameon=False, fontsize=7.5, handlelength=0.9, handleheight=0.9)
    fig.suptitle(f"Electricity generation in Germany, {label}", x=0.01, ha="left", fontweight="bold",
                 fontsize=10)
    save(fig, out, "mix")

    # --- 3. curtailment by technology --------------------------------------------------------
    curt = pd.DataFrame({k: (curtailment(grid, "DE", v) - curtailment(market, "DE", v)).clip(lower=0)
                         for k, v in CURT_TECH.items()}).loc[sns]
    curt_mkt = pd.DataFrame({k: curtailment(market, "DE", v) for k, v in CURT_TECH.items()}).loc[sns]
    S.update({f"curtailment_{k}": v for k, v in curt.items()})
    S.update({f"curtailment_market_run_{k}": v for k, v in curt_mkt.items()})
    S["curtailment_model_scored"] = pred.curtailment_model
    S["curtailment_observed"] = obs.curtailment_mw
    day = t.date
    daily = curt.groupby(day).sum() / 1e3
    daily_obs = obs.curtailment_mw.groupby(day).sum() / 1e3

    fig, axes = plt.subplots(2, 1, figsize=(7.2, 5.4))
    ax = axes[0]
    stack(ax, t, curt / 1e3)
    ax.step(t, obs.curtailment_mw / 1e3, where="post", color=INK, lw=0.9)
    ax.set_title("Grid-caused curtailment by technology (area) and observed TSO total (line), GW",
                 loc="left", fontsize=9)
    st.legend_squares(ax, [(st.GROUPS[k], k) for k in reversed(CURT_TECH)], loc="upper right", fontsize=7.5)
    day_axis(ax, t)
    ax = axes[1]
    x = np.arange(len(daily))
    bottom = np.zeros(len(daily))
    for k in CURT_TECH:
        ax.bar(x - 0.2, daily[k], 0.38, bottom=bottom, color=st.GROUPS[k], edgecolor="white", lw=0.6)
        bottom += daily[k].values
    st.bars(ax, x + 0.2, daily_obs.values, color=INK, width=0.38, labels=False)
    for xi, (m_, o_) in enumerate(zip(bottom, daily_obs.values)):
        ax.annotate(f"{m_:.0f}", (xi - 0.2, m_), xytext=(0, 3), textcoords="offset points", ha="center",
                    fontsize=7.5, color=st.TEXT)
        ax.annotate(f"{o_:.0f}", (xi + 0.2, o_), xytext=(0, 3), textcoords="offset points", ha="center",
                    fontsize=7.5, color=st.TEXT)
    ax.set_xticks(x, [pd.Timestamp(d).strftime("%a %d") for d in daily.index])
    ax.set_title("Daily curtailment, GWh: model by technology (left), observed TSO (right, ink)",
                 loc="left", fontsize=9)
    ax.text(0.99, 0.97, f"week: model {curt.sum().sum() / 1e3:,.0f} GWh (scored, clipped once over all "
            f"carriers: {metrics.curtailment_model_gwh:,.0f}), observed {obs.curtailment_mw.sum() / 1e3:,.0f} GWh",
            transform=ax.transAxes, ha="right", va="top", fontsize=7.5, color=st.TEXT)
    fig.suptitle(f"Curtailment of wind and solar in Germany, {label}", x=0.01, ha="left",
                 fontweight="bold", fontsize=10)
    save(fig, out, "curtailment")

    # --- 4. prices ---------------------------------------------------------------------------
    price = zone_price(market, ZONE).loc[sns]
    S["price_model"], S["price_observed"] = price, obs.price_eur_mwh
    S["price_grid_run_DE"] = zone_price(grid, ["DE"]).loc[sns]  # load-weighted nodal price, for reference
    fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.2), width_ratios=[2.2, 1])
    ax = axes[0]
    ax.plot(t, obs.price_eur_mwh, color=INK, lw=1.0)
    ax.plot(t, price, color=MODEL, lw=1.3)
    ax.axhline(0, color=INK, lw=0.5)
    ax.set_title("Hourly day-ahead price DE-LU, EUR/MWh", loc="left", fontsize=9)
    ax.legend(handles=[plt.Line2D([], [], color=MODEL, lw=1.3, label="model"),
                       plt.Line2D([], [], color=INK, lw=1.0, label="observed")],
              loc="upper right", ncols=2, frameon=False, fontsize=7.5)
    day_axis(ax, t)
    ax = axes[1]
    h = np.arange(1, len(sns) + 1)
    ax.plot(h, np.sort(obs.price_eur_mwh.values)[::-1], color=INK, lw=1.0)
    ax.plot(h, np.sort(price.values)[::-1], color=MODEL, lw=1.3)
    ax.axhline(0, color=INK, lw=0.5)
    ax.set_xlim(0, len(sns))
    ax.set_title("Price duration curve", loc="left", fontsize=9)
    ax.set_xlabel("hours of the week")
    note(ax, f"negative hours: model {(price < 0).sum()}, observed {(obs.price_eur_mwh < 0).sum()}")
    fig.suptitle(f"Day-ahead price, {label}  (mean absolute error {(price - obs.price_eur_mwh).abs().mean():.1f})",
                 x=0.01, ha="left", fontweight="bold", fontsize=10)
    save(fig, out, "prices")

    # --- 5. import/export per neighbour ------------------------------------------------------
    imp_market = border_imports(market, ZONE).loc[sns]  # zone DE+LU as one side
    imp_market["LU"] = border_imports(market, ["DE"]).loc[sns]["LU"]  # inside the zone (copper links)
    imp_grid = border_imports(grid, ["DE"]).loc[sns]
    for v, df in (("market", imp_market), ("grid", imp_grid)):
        S.update({f"import_{v}_{c}": df[c] for c in df.columns})
    S.update({f"import_commercial_{c}": cbet[c] for c in NEIGHBOURS})
    S.update({f"import_physical_{c}": cbpf[c] for c in NEIGHBOURS})

    for v, model, ref, refname in (("market", imp_market, cbet, "commercial exchange"),
                                   ("grid", imp_grid, cbpf, "physical flow")):
        fig, axes = plt.subplots(3, 4, figsize=(7.6, 5.6), sharex=True, sharey=True)
        panels = [*NEIGHBOURS, "sum"]
        for ax, c in zip(axes.flat, panels):
            ax.axhline(0, color=INK, lw=0.5)
            ax.plot(t, ref[c] / 1e3, color=INK, lw=0.8)
            if c == "sum":
                ax.plot(t, model.drop(columns="LU" if v == "market" else []).sum(axis=1) / 1e3,
                        color=MODEL, lw=1.1)
                ax.set_title("Sum of all borders", loc="left", fontsize=8.5)
            elif c in NOT_MODELLED:
                ax.set_title(f"{NEIGHBOURS[c]} (not modelled)", loc="left", fontsize=8.5)
            else:
                ax.plot(t, model[c] / 1e3, color=MODEL, lw=1.1)
                extra = " (inside zone)" if v == "market" and c == "LU" else ""
                ax.set_title(NEIGHBOURS[c] + extra, loc="left", fontsize=8.5)
            ax.xaxis.set_major_locator(mdates.DayLocator(interval=2, tz=t.tz))
            ax.xaxis.set_major_formatter(mdates.DateFormatter("%d", tz=t.tz))
            ax.set_xlim(t[0], t[-1])
        axes[2, 1].legend(handles=[plt.Line2D([], [], color=MODEL, lw=1.1, label=f"model, {v} run"),
                                   plt.Line2D([], [], color=INK, lw=0.8, label=f"observed {refname}")],
                          loc="lower left", frameon=False, fontsize=7)
        fig.suptitle(f"Net import into Germany per border, {label}, GW (positive = import)", x=0.01,
                     ha="left", fontweight="bold", fontsize=10)
        save(fig, out, f"borders_{v}")

    weekly = pd.DataFrame({
        "commercial (observed)": cbet[list(NEIGHBOURS)].sum(),
        "market run": imp_market.reindex(columns=list(NEIGHBOURS)).sum(),
        "physical (observed)": cbpf[list(NEIGHBOURS)].sum(),
        "grid run": imp_grid.reindex(columns=list(NEIGHBOURS)).sum(),
    }) / 1e3  # GWh
    fig, ax = plt.subplots(figsize=(7.2, 3.4))
    x = np.arange(len(weekly))
    styles = [(INK, 1, -0.3), (MODEL, 1, -0.1), (INK, st.TINT, 0.1), (MODEL, st.TINT, 0.3)]
    for (col, (c, a, dx)) in zip(weekly.columns, styles):
        ax.bar(x + dx, weekly[col].fillna(0), 0.19, color=c, alpha=a, lw=0, zorder=2)
    ax.axhline(0, color=INK, lw=0.5)
    ax.set_xticks(x, [c + ("*" if c in NOT_MODELLED else "") for c in weekly.index])
    lo, hi = ax.get_ylim()
    ax.set_ylim(lo, hi + 0.25 * (hi - lo))
    st.legend_squares(ax, [(c, col, a) for col, (c, a, _) in zip(weekly.columns, styles)],
                      loc="upper left", ncols=4, fontsize=7.5)
    ax.set_title(f"Weekly net import into Germany per border, {label}, GWh", loc="left")
    ax.set_xlabel("* not modelled; LU in the market run: inside the price zone", fontsize=7.5,
                  color=st.FAINT, loc="right")
    save(fig, out, "borders_weekly")

    # --- 6. CSV + checks ---------------------------------------------------------------------
    df = pd.DataFrame(S).loc[sns]
    df.index.name = "time_utc"
    df.insert(0, "time_local", t.strftime("%Y-%m-%d %H:%M"))
    df.round(2).to_csv(out / f"diagnostics_{week}.csv")

    checks = {
        "curtailment per technology, GWh": curt.sum().sum() / 1e3,
        "curtailment scored (metrics.csv), GWh": metrics.curtailment_model_gwh,
        "max |price - predictions.csv|, EUR/MWh": (price - pred.price_model).abs().max(),
        "max |energy balance| market, MW": balance["market"].abs().max(),
        "max |energy balance| grid, MW": balance["grid"].abs().max(),
    }
    print(f"\n== {week}")
    for k, v in checks.items():
        print(f"  {k}: {v:,.3f}")

    rows = []
    for k in CURT_TECH:
        rows.append(("curtailment", k, "model", curt[k].sum()))
    rows.append(("curtailment", "total", "model scored", pred.curtailment_model.sum()))
    rows.append(("curtailment", "total", "observed", obs.curtailment_mw.sum()))
    for src, m in mixes.items():
        for c in m.columns:
            rows.append(("generation", c, src, m[c].sum()))
    rows.append(("load", "DE", "model", load.sum()))
    rows.append(("load", "DE", "observed", meas["Load"].sum()))
    for k in CURT_TECH:
        rows.append(("available", k, "model", avail[k].sum()))
        rows.append(("available", k, "measured output", measured_vre[k].sum()))
    for src, col in zip(weekly.columns, weekly.columns):
        for c in weekly.index:
            rows.append(("net import", c, src, weekly.loc[c, col] * 1e3))
    s = pd.DataFrame(rows, columns=["quantity", "item", "source", "gwh"])
    s["gwh"] = (s.gwh / 1e3).round(1)
    s.insert(0, "week", week)
    return s, checks


if __name__ == "__main__":
    summaries = [diagnose(w, lbl)[0] for w, lbl in WEEKS.items()]
    pd.concat(summaries).to_csv(DEST / "summary.csv", index=False)
