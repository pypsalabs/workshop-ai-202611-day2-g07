"""Overview figures of the M1 report (REPORT.md), from summary.csv and the per-week diagnostics CSVs.

Run from the repo root after diagnostics.py (no networks are loaded, a few seconds):
    pixi run python workshop/interchange/2026-12-11_diagnostics/report.py [OUTDIR]

Writes into report/: inputs_gap, dispatch_gap, curtailment_split, border_gap (.png 300 dpi, .pdf) and
scores.csv. Model in blue, observed in ink (workshop style); observed also differs by marker shape.
"""

import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

sys.path.insert(0, "workshop/plotstyle")
import studystyle as st  # noqa: E402

st.use()
HERE = Path(__file__).parent
# Optional first argument: the folder diagnostics.py wrote to (default: this folder, the M1 baseline).
SRC = Path(sys.argv[1]) if len(sys.argv) > 1 else HERE
OUT = SRC / "report"
OUT.mkdir(parents=True, exist_ok=True)
WEEKS = {"2025-01-06": "6 to 12 January", "2025-06-23": "23 to 29 June"}
MODEL, INK, LINK = "#0072B2", st.TEXT, "#c4c4c4"
S = pd.read_csv(SRC / "summary.csv")


def get(quantity, source):
    d = S[(S.quantity == quantity) & (S.source == source)]
    return d.pivot(index="item", columns="week", values="gwh")


def dumbbell(axes, model, obs, rows, title, unit="GWh", ratio=True, note=""):
    """One panel per week: per row a grey link, observed (ink diamond) and model (blue dot)."""
    for ax, (week, label) in zip(axes, WEEKS.items()):
        m, o = model[week].reindex(rows).fillna(0), obs[week].reindex(rows).fillna(0)
        y = np.arange(len(rows))[::-1]
        ax.hlines(y, np.minimum(m, o), np.maximum(m, o), color=LINK, lw=2, zorder=1)
        ax.scatter(o, y, marker="D", s=30, color=INK, zorder=3, lw=0, label="observed")
        ax.scatter(m, y, marker="o", s=42, color=MODEL, zorder=4, edgecolor="white", lw=1, label="model")
        lo, hi = min(m.min(), o.min(), 0), max(m.max(), o.max())
        span = hi - lo
        ax.set_xlim(lo - 0.04 * span, hi + 0.28 * span)
        for yi, mi, oi in zip(y, m, o):
            if ratio and oi > 0:
                txt = f"×{mi / oi:.1f}"
            else:
                txt = f"{mi - oi:+,.0f}"
            ax.annotate(txt, (hi + 0.04 * span, yi), va="center", fontsize=7.5, color=st.TEXT)
        ax.axvline(0, color=INK, lw=0.5) if lo < 0 else None
        ax.set_yticks(y, rows)
        if ax is not axes[0]:
            ax.tick_params(labelleft=False)
        ax.grid(axis="y", visible=False)
        ax.grid(axis="x", visible=True, color=st.GRID, lw=0.5)
        ax.set_title(label, loc="left", fontsize=9)
        ax.tick_params(axis="y", length=0)
    axes[-1].legend(loc="lower right", frameon=False, fontsize=7.5, handletextpad=0.3,
                    bbox_to_anchor=(1, 1.06), ncols=2, borderaxespad=0)
    if note:
        axes[0].figure.supxlabel(note, x=0.01, ha="left", fontsize=7.5, color=st.FAINT)
    axes[0].figure.suptitle(f"{title}, {unit} per week", x=0.01, ha="left", fontweight="bold",
                            fontsize=10)


def save(fig, name):
    fig.savefig(OUT / f"{name}.png", dpi=300)
    fig.savefig(OUT / f"{name}.pdf")
    plt.close(fig)


# 1. inputs: wind and solar available in the model vs measured output ------------------------------
rows = ["Offshore wind", "Onshore wind", "Solar"]
fig, axes = plt.subplots(1, 2, figsize=(7.2, 2.3), sharey=True)
dumbbell(axes, get("available", "model"), get("available", "measured output"), rows,
         "Wind and solar in Germany: available in the model vs measured output",
         note="Labels: model ÷ measured. Measured output is after curtailment (TSO-ordered: "
         "322 GWh in Jan, 230 GWh in Jun).")
save(fig, "inputs_gap")

# 2. dispatch: market run vs observed, conventional groups + net import ---------------------------
rows = ["Lignite", "Coal", "Gas", "Oil", "Biomass", "Hydro", "Net import"]
fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.2), sharey=True)
dumbbell(axes, get("generation", "market"), get("generation", "observed"), rows,
         "Dispatch in Germany: model market run vs observed", ratio=False,
         note="Labels: model minus observed, GWh. Net import negative = export. Observed = "
         "public net generation (Energy-Charts); biomass includes waste.")
save(fig, "dispatch_gap")

# 3. curtailment: model by technology vs observed total -------------------------------------------
cm = get("curtailment", "model").reindex(["Onshore wind", "Offshore wind", "Solar"])
co = get("curtailment", "observed").loc["total"]
fig, ax = plt.subplots(figsize=(5.6, 3.0))
x = 0
ticks, labels = [], []
for week, label in WEEKS.items():
    bottom = 0
    for g in cm.index:
        ax.bar(x, cm.loc[g, week], 0.6, bottom=bottom, color=st.GROUPS[g], edgecolor="white", lw=1.2,
               zorder=2)
        bottom += cm.loc[g, week]
    ax.annotate(f"{bottom:,.0f}", (x, bottom), xytext=(0, 3), textcoords="offset points", ha="center",
                fontsize=7.5, color=st.TEXT)
    st.bars(ax, [x + 0.7], [co[week]], color=INK, width=0.6)
    ticks += [x, x + 0.7]
    labels += [f"model\n{label}", f"observed\n{label}"]
    x += 2
ax.set_xticks(ticks, labels, fontsize=7.5)
st.legend_squares(ax, [(st.GROUPS[g], g) for g in reversed(cm.index)] + [(INK, "observed (TSO, total)")],
                  loc="upper left", fontsize=7.5, bbox_to_anchor=(0.02, 1))
ax.set_title("Grid-caused curtailment in Germany, GWh per week", loc="left")
save(fig, "curtailment_split")

# 4. borders: market run vs observed commercial exchange ------------------------------------------
rows = ["AT", "BE", "CH", "CZ", "DK", "FR", "NL", "PL", "NO", "SE"]
fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.6), sharey=True)
dumbbell(axes, get("net import", "market run"), get("net import", "commercial (observed)"), rows,
         "Net import into Germany per border: market run vs observed commercial exchange", ratio=False,
         note="Labels: model minus observed, GWh. Positive = import. NO and SE are not modelled "
         "(model 0). LU left out: inside the price zone in the market run.")
save(fig, "border_gap")

# scores (from the scoring rule's metrics.csv) ----------------------------------------------------
m = pd.concat([pd.read_csv(f"results/de-backcast-2025/backcast/weeks/{w}/metrics.csv") for w in WEEKS])
cols = ["week", "price_mae", "price_bias", "price_correlation", "price_model_mean", "price_observed_mean",
        "negative_price_hours_model", "negative_price_hours_observed", "curtailment_daily_mae_gwh",
        "curtailment_model_gwh", "curtailment_observed_gwh", "curtailment_daily_correlation"]
m[cols].round(2).to_csv(OUT / "scores.csv", index=False)
print(m[cols].round(2).T.to_string())

# 5. price response: output per technology by price band, observed (own price) vs model (own price) -----
BANDS, BLABELS = [-1e4, 0, 50, 100, 150, 1e4], ["≤0", "0–50", "50–100", "100–150", ">150"]
TECHS = ["Lignite", "Coal", "Gas", "Biomass", "Net import"]
rows = []
fig, axes = plt.subplots(2, len(TECHS), figsize=(7.6, 4.4), sharex=True)
for r, (week, label) in enumerate(WEEKS.items()):
    d = pd.read_csv(SRC / week / f"diagnostics_{week}.csv", index_col=0)
    for src, price, color, marker in (("observed", d.price_observed, INK, "D"),
                                      ("market", d.price_model, MODEL, "o")):
        band = pd.cut(price, BANDS, labels=BLABELS)
        for c, tech in enumerate(TECHS):
            g = (d[f"gen_{src}_{tech}"] / 1e3).groupby(band, observed=False)
            mean, hours = g.mean(), g.size()
            for b in BLABELS:
                rows.append((week, src, tech, b, hours[b], mean[b]))
            ok = hours > 0
            x = np.arange(len(BLABELS))[ok.values]
            ax = axes[r, c]
            ax.plot(x, mean[ok].values, color=color, lw=1.2, marker=marker, ms=4.5 if marker == "o" else 4,
                    mew=0, zorder=3, label="model, market run" if src == "market" else "observed")
    for c, tech in enumerate(TECHS):
        ax = axes[r, c]
        ax.axhline(0, color=INK, lw=0.5)
        ax.set_title(f"{tech}" if r == 0 else "", loc="left", fontsize=8.5)
        ax.set_xticks(range(len(BLABELS)), BLABELS, fontsize=6.5, rotation=45)
        ax.tick_params(axis="y", labelsize=7)
    axes[r, 0].set_ylabel(label, fontsize=8, color=st.TEXT)
axes[1, 0].legend(loc="upper left", frameon=False, fontsize=7)
fig.suptitle("Output in Germany by day-ahead price band, GW (mean per band)", x=0.01, ha="left",
             fontweight="bold", fontsize=10)
fig.supxlabel("Price band, EUR/MWh (observed output by observed price, model output by model price). "
              "Biomass incl. waste; net import negative = export.", x=0.01, ha="left", fontsize=7.5,
              color=st.FAINT)
save(fig, "price_response")
pr = pd.DataFrame(rows, columns=["week", "source", "technology", "price_band", "hours", "mean_gw"])
pr.round(2).to_csv(OUT / "price_response.csv", index=False)
print(pr[pr.source == "observed"].pivot_table(index=["week", "price_band"], columns="technology",
                                               values="mean_gw", sort=False).round(1).to_string())
print(pr[pr.source == "market"].pivot_table(index=["week", "price_band"], columns="technology",
                                             values="mean_gw", sort=False).round(1).to_string())
