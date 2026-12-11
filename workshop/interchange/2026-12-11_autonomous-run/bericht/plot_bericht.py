"""Figures for BERICHT.md: the calibration path of the current model line, read only from files.

    pixi run python workshop/interchange/2026-12-11_autonomous-run/bericht/plot_bericht.py

Reads the scores of each step from the diagnostics folders (no model run). Writes score_path.csv and
fig_scores / fig_curtailment (.png, .pdf) next to this script.
"""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import pandas as pd

ROOT = next(p for p in [Path.cwd(), *Path.cwd().parents] if (p / "workshop/plotstyle").is_dir())
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
import studystyle as st  # noqa: E402

IX = ROOT / "workshop/interchange"
RUN = IX / "2026-12-11_autonomous-run"
OUT = Path(__file__).parent

# Current model line (calibration.py: M2.1, M2.3, C1, C2, B2, B4). B2a (off) and B3 (open) not in it.
STEPS = [
    ("Baseline", IX / "2026-12-11_diagnostics/report/scores.csv"),
    ("M2.1", IX / "2026-12-11_wind-calibration/diag_1_relocation/report/scores.csv"),
    ("M2.2", IX / "2026-12-11_wind-calibration/diag_2_curves/report/scores.csv"),
    ("M2.3", IX / "2026-12-11_wind-calibration/diag_3_year_seasonal/report/scores.csv"),
    ("B1", RUN / "B1_M3b/diag/report/scores.csv"),
    ("C1+C2", RUN / "val/01_start_C1C2"),  # re-solved start state, metrics.csv per week
    ("B2", RUN / "B2_on_C1C2/diag/report/scores.csv"),
    ("B4", RUN / "B4_ntc/diag/report/scores.csv"),
]
WEEKS = {"2025-01-06": "Januar", "2025-06-23": "Juni"}
COL = {"Januar": "#0072B2", "Juni": "#D55E00"}  # validated: CVD dE 21.9, normal dE 31.2


def load(path: Path) -> pd.DataFrame:
    if path.is_dir():
        df = pd.concat(pd.read_csv(path / w / "metrics.csv") for w in WEEKS)
    else:
        df = pd.read_csv(path)
    df["week"] = df["week"].astype(str)
    return df.set_index("week").loc[list(WEEKS)]


rows = []
for step, path in STEPS:
    d = load(path)
    for w, name in WEEKS.items():
        r = d.loc[w]
        rows.append({
            "step": step, "week": name,
            "price_mae": round(r.price_mae, 2), "price_bias": round(r.price_bias, 2),
            "curt_mae": round(r.curtailment_daily_mae_gwh, 2),
            "curt_model_gwh": round(r.curtailment_model_gwh, 1),
            "curt_observed_gwh": round(r.curtailment_observed_gwh, 1),
            "source": str(path.relative_to(ROOT)),
        })
df = pd.DataFrame(rows)
df.to_csv(OUT / "score_path.csv", index=False)

st.use()
labels = [s for s, _ in STEPS]
x = range(len(labels))

# Figure 1: score path, two panels (different units, one axis each)
fig, axes = plt.subplots(1, 2, figsize=(8.4, 3.4))
for ax, col, title in [
    (axes[0], "price_mae", "Preisfehler (MAE), EUR/MWh"),
    (axes[1], "curt_mae", "Abregelungsfehler (MAE), GWh/Tag"),
]:
    for name in WEEKS.values():
        y = df[df.week == name].set_index("step").loc[labels, col].values
        st.line(ax, x, y, COL[name], label=name)
    ax.set_xticks(list(x), labels, fontsize=7.5)
    ax.set_ylim(0, None)
    ax.set_title(title, loc="left")
    ax.axvline(4.5, color="#dcdcdc", lw=0.8, zorder=0)
    ax.text(4.55, 0.02, "ab hier Netzlauf\nals Redispatch (C2)", transform=ax.get_xaxis_transform(),
            fontsize=7, color="#aaaaaa", va="bottom")
fig.suptitle("Kalibrierpfad, Trainingswochen 2025", x=0.01, ha="left", fontweight="bold")
fig.savefig(OUT / "fig_scores.png", dpi=300)
fig.savefig(OUT / "fig_scores.pdf")
plt.close(fig)

# Figure 2: weekly curtailment, model per step against observed
fig, axes = plt.subplots(1, 2, figsize=(8.4, 3.4), sharey=True)
for ax, name in zip(axes, WEEKS.values()):
    d = df[df.week == name].set_index("step").loc[labels]
    st.bars(ax, list(x), d.curt_model_gwh.round(0).values, color="#0072B2")
    obs = d.curt_observed_gwh.iloc[0]
    ax.axhline(obs, color="#222222", lw=1.2)
    ax.set_xticks(list(x), labels, fontsize=7.5)
    ax.set_title(f"{name}, GWh je Woche (Linie: beobachtet {obs:.0f})", loc="left")
fig.suptitle("Netzbedingte Abregelung in Deutschland, Modell gegen beobachtet",
             x=0.01, ha="left", fontweight="bold")
fig.savefig(OUT / "fig_curtailment.png", dpi=300)
fig.savefig(OUT / "fig_curtailment.pdf")
plt.close(fig)
print(df.to_string(index=False))
