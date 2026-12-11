"""M2 preparation: offshore capacity per node and sea in the model vs the published split, and what moving
capacity alone would do to the weekly available offshore energy (no fit, no model change).

Run from the repo root:  pixi run python workshop/interchange/2026-12-11_wind-fit/prepare_offshore.py
Sea of a node: Baltic if the connection bus lies east of 10.0 °E (Lubmin, Rostock area), else North Sea.
Relocation sketch: keep the German offshore total of the model, set the Baltic share to the published one
(1,831 of 9,222 MW at 31.12.2024, WindGuard) and scale every node's p_nom within its sea pro rata.
"""

from pathlib import Path

import pandas as pd
import pypsa

HERE = Path(__file__).parent
WEEKS = ["2025-01-06", "2025-06-23"]
REF = pd.read_csv(HERE / "offshore_by_sea_reference.csv")
ref_sea = REF[REF.state.isin(["total", "Mecklenburg-Vorpommern"])].set_index("sea").capacity_mw_2024_12_31
baltic_share = ref_sea["Baltic"] / ref_sea.sum()

rows, nodes = [], None
for week in WEEKS:
    n = pypsa.Network(f"results/de-backcast-2025/backcast/weeks/{week}/solved_grid.nc")
    g = n.generators[n.generators.carrier.str.startswith("offwind")
                     & (n.generators.bus.map(n.buses.country) == "DE")]
    sea = (n.buses.x[g.bus] > 10.0).map({True: "Baltic", False: "North Sea"}).set_axis(g.index)
    total = g.p_nom.sum()
    target = {"Baltic": baltic_share * total, "North Sea": (1 - baltic_share) * total}
    scale = sea.map({s: target[s] / g.p_nom[sea == s].sum() for s in target})
    start = pd.Timestamp(week, tz="Europe/Berlin").tz_convert("UTC").tz_localize(None)
    sns = n.snapshots[(n.snapshots >= start) & (n.snapshots < start + pd.Timedelta("168h"))]
    pmax = n.generators_t.p_max_pu.loc[sns, g.index]
    fc = pd.read_csv(HERE / f"forecast_wind_{week}.csv", index_col=0, parse_dates=True).reindex(sns)
    ms = pd.read_csv(HERE / f"measured_generation_{week}.csv", index_col=0, parse_dates=True).reindex(sns)
    rows.append({
        "week": week,
        "available_now_gwh": (pmax * g.p_nom).sum().sum() / 1e3,
        "available_relocated_gwh": (pmax * g.p_nom * scale).sum().sum() / 1e3,
        "forecast_gwh": fc["Wind offshore"].sum() / 1e3,
        "measured_gwh": ms["Wind offshore"].sum() / 1e3,
        "cf_now": (pmax * g.p_nom).sum(axis=1).mean() / total,
        "cf_relocated": (pmax * g.p_nom * scale).sum(axis=1).mean() / total,
    })
    if nodes is None:
        nodes = (pd.DataFrame({"bus": g.bus, "sea": sea, "x": n.buses.x[g.bus].values, "y": n.buses.y[g.bus].values,
                               "p_nom_mw": g.p_nom, "p_nom_relocated_mw": g.p_nom * scale})
                 .groupby(["bus", "sea", "x", "y"]).sum().reset_index())

nodes.round(3).to_csv(HERE / "offshore_nodes_model.csv", index=False)
res = pd.DataFrame(rows).round(3)
res.to_csv(HERE / "offshore_relocation_effect.csv", index=False)
print(nodes.groupby("sea")[["p_nom_mw", "p_nom_relocated_mw"]].sum().round(0))
print(res.to_string(index=False))
