"""Per-step summary for the AUTO run: curtailment per technology (grid minus market, GWh per week),
load shedding, negative-price hours and mean price of the training weeks, from a diagnostics folder
written by workshop/interchange/2026-12-11_diagnostics/diagnostics.py and the metrics.csv files.

    pixi run python workshop/interchange/2026-12-11_autonomous-run/step_summary.py <diag_dir> <out_csv>
"""

import sys
from pathlib import Path

import pandas as pd

diag, out = Path(sys.argv[1]), Path(sys.argv[2])
rows = []
for week in ("2025-01-06", "2025-06-23"):
    d = pd.read_csv(diag / week / f"diagnostics_{week}.csv")
    m = pd.read_csv(f"results/de-backcast-2025/backcast/weeks/{week}/metrics.csv").iloc[0]
    row = {"week": week}
    for tech in ("Onshore wind", "Offshore wind", "Solar"):
        row[f"curt_grid_{tech}_gwh"] = d[f"curtailment_{tech}"].sum() / 1e3
        row[f"curt_market_{tech}_gwh"] = d[f"curtailment_market_run_{tech}"].sum() / 1e3
    row["curt_scored_gwh"] = d["curtailment_model_scored"].sum() / 1e3
    row["curt_observed_gwh"] = d["curtailment_observed"].sum() / 1e3
    for k in ("price_mae", "price_bias", "price_model_mean", "curtailment_daily_mae_gwh",
              "negative_price_hours_model", "negative_price_hours_observed",
              "load_shedding_grid_mwh", "load_shedding_market_mwh"):
        row[k] = m[k]
    # countertrade abroad in the grid run (redispatch C2): energy of the countertrade generators
    import pypsa
    gn = pypsa.Network(f"results/de-backcast-2025/backcast/weeks/{week}/solved_grid.nc")
    ct = gn.generators.index[gn.generators.carrier == "countertrade"]
    row["countertrade_twh"] = (gn.generators_t.p[ct].abs().sum().sum() / 1e6) if len(ct) else 0.0
    rows.append(row)
df = pd.DataFrame(rows).set_index("week").round(2)
df.to_csv(out)
print(df.T.to_string())
