"""Final training-week scores (metrics_summary.csv): model against observed, price and curtailment.

    pixi run python workshop/interchange/2026-12-11_autonomous-run/final_results/plot_metrics_summary.py
"""

import sys
from pathlib import Path

import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

HERE = Path(__file__).parent
ROOT = next(p for p in [HERE, *HERE.parents] if (p / "workshop/plotstyle").is_dir())
sys.path.insert(0, str(ROOT / "workshop/plotstyle"))
import studystyle as st  # noqa: E402

st.use()
m = pd.read_csv(HERE / "metrics_summary.csv")
weeks = {"2025-01-06": "6–12 Jan", "2025-06-23": "23–29 Jun"}
m["label"] = m.week.map(weeks)
x = np.arange(len(m))
w = 0.36
OBS, MOD = "#222222", "#0072B2"

fig, axes = plt.subplots(1, 2, figsize=(7.2, 3.4))
panels = [
    ("Day-ahead price DE-LU, weekly mean, EUR/MWh", "price_observed_mean", "price_model_mean",
     "price_mae", "MAE {:.1f} EUR/MWh", "{:.0f}"),
    ("TSO curtailment, weekly total, GWh", "curtailment_observed_gwh", "curtailment_model_gwh",
     "curtailment_daily_mae_gwh", "MAE {:.1f} GWh/day", "{:.0f}"),
]
for ax, (title, obs, mod, mae, mae_fmt, fmt) in zip(axes, panels):
    for off, col, colour, name in ((-w / 2, obs, OBS, "observed"), (w / 2, mod, MOD, "model")):
        bars = ax.bar(x + off, m[col], w, color=colour, label=name)
        for b, v in zip(bars, m[col]):
            ax.text(b.get_x() + b.get_width() / 2, v, fmt.format(v), ha="center", va="bottom",
                    fontsize=7.5, color="#222222")
    ax.set_xticks(x, [f"{lab}\n{mae_fmt.format(v)}" for lab, v in zip(m.label, m[mae])])
    ax.set_title(title, loc="left", fontsize=9)
    ax.set_ylim(0, m[[obs, mod]].to_numpy().max() * 1.15)
axes[0].legend(frameon=False, loc="upper right", fontsize=7.5)
fig.suptitle("Training weeks 2025, final model (state B3), model against observed", x=0.01,
             ha="left", fontweight="bold", fontsize=10)
for ext in ("png", "pdf"):
    fig.savefig(HERE / f"metrics_summary.{ext}", dpi=300)
print("written", HERE / "metrics_summary.png")
