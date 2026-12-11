"""Installed capacity in Germany and wind/solar availability in the two training weeks.

Numbers from pypsa's n.statistics; figures in the workshop style. Run from the repo root:
    pixi run python workshop/interchange/2026-12-11_inputs/plot_inputs.py
Availability per hour = used (statistics.supply) + curtailed (statistics.curtailment) = p_max_pu * p_nom.
"""

import sys
from pathlib import Path

import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import pandas as pd
import pypsa

sys.path.insert(0, "workshop/plotstyle")
import studystyle as st

st.use()
OUT = Path(__file__).parent
WEEKS = {"2025-01-06": "6 to 12 January", "2025-06-23": "23 to 29 June"}
VRE = ["offwind-ac", "offwind-dc", "offwind-float", "onwind", "solar", "solar-hsat"]


def net(week, variant="grid"):
    return pypsa.Network(f"results/de-backcast-2025/backcast/weeks/{week}/solved_{variant}.nc")


def de(df):
    """Keep German rows of a statistics result grouped by (component, country, carrier)."""
    return df.xs("DE", level="country").groupby(level="carrier").sum()


# --- 1. Installed capacity in Germany ---------------------------------------------------
n = net("2025-01-06")
cap = de(n.statistics.installed_capacity(groupby=["country", "carrier"]))  # generators + storage units, MW
cap = cap.drop("Load shedding", errors="ignore") / 1e3
cap_g = st.by_group(cap)
cap_g = cap_g[cap_g >= 0.05]  # drop empty groups (geothermal 0.03 GW)
cap_g.rename("GW").round(2).to_csv(OUT / "capacity_DE_gw.csv")

fig, ax = plt.subplots(figsize=(5.6, 3.4))
st.bars(ax, range(len(cap_g)), cap_g.values, color=[st.GROUPS[g] for g in cap_g.index], fmt="{:,.1f}")
ax.set_xticks(range(len(cap_g)), [g.replace(" wind", "\nwind") for g in cap_g.index], fontsize=7.5)
ax.set_title("Installed capacity in Germany, model 2025, GW", loc="left")
fig.savefig(OUT / "capacity_DE.png", dpi=300)
fig.savefig(OUT / "capacity_DE.pdf")

# --- 2. Wind and solar availability in the training weeks -------------------------------
fig, axes = plt.subplots(2, 1, figsize=(7.2, 5.6), sharey=True)
rows = []
for ax, (week, label) in zip(axes, WEEKS.items()):
    n = net(week)
    kw = dict(groupby=["country", "carrier"], carrier=VRE, aggregate_time=False)
    avail = de(n.statistics.supply(**kw)).add(de(n.statistics.curtailment(**kw)), fill_value=0)
    avail = st.by_group(avail).T / 1e3  # snapshots x groups, GW
    # scored week only: Monday 00:00 to Sunday 24:00 Berlin time, snapshots are UTC
    start = pd.Timestamp(week, tz="Europe/Berlin").tz_convert("UTC").tz_localize(None)
    avail = avail.loc[start : start + pd.Timedelta("167h")]
    avail.index = avail.index.tz_localize("UTC").tz_convert("Europe/Berlin")
    rows.append(avail.assign(week=week))

    ax.stackplot(avail.index, avail.T.values, colors=[st.GROUPS[g] for g in avail.columns], linewidth=0)
    total = avail.sum(axis=1)
    ax.set_title(f"Wind and solar available in Germany, {label} 2025, GW", loc="left")
    ax.annotate(f"mean {total.mean():.0f} GW, peak {total.max():.0f} GW", (1, 1), xycoords="axes fraction",
                xytext=(0, 6), textcoords="offset points", ha="right", va="bottom", fontsize=7.5, color=st.TEXT)
    ax.xaxis.set_major_locator(mdates.DayLocator(tz=avail.index.tz))
    ax.xaxis.set_major_formatter(mdates.DateFormatter("%a %d", tz=avail.index.tz))
    ax.set_xlim(avail.index[0], avail.index[-1])
st.legend_squares(axes[0], [(st.GROUPS[g], g) for g in reversed(avail.columns)],
                  loc="upper right", fontsize=7.5, bbox_to_anchor=(1, 0.97))
fig.savefig(OUT / "availability_DE_training_weeks.png", dpi=300)
fig.savefig(OUT / "availability_DE_training_weeks.pdf")

av = pd.concat(rows)
av.to_csv(OUT / "availability_DE_training_weeks_gw.csv")
print(cap_g.round(1))
print(av.groupby("week").mean().round(1))
print("capacity factor:\n", (av.groupby("week").mean() / cap_g[av.columns.drop("week")]).round(2))
