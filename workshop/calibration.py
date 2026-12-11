# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT
"""
Your calibration of the 2025 backcast.

``calibrate`` is called by ``scripts/backcast/solve_week.py`` for every week
and for both variants, after the week has been cut out of the 2025 network and
before it is solved. Change the network ``n`` in place. The steps applied are
listed in workshop/plan/README.md (score table).

Your predictions for the test week (15 to 21 September 2025) are made with
this function too, so write changes that hold for any week of 2025. Changes
tuned to the observed prices or curtailment of the two training weeks fit
those weeks and not the test week.

Changes that need the full workflow (for example another number of nodes) go
into a config file instead; see workshop/BACKCAST.md.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import pypsa

# --- M2.1: offshore wind capacity to the right sea ------------------------------------------------
# PyPSA-Eur spreads the national offshore total by near-shore potential and puts about half of it at
# Baltic nodes. Published split at 31.12.2024 (Deutsche WindGuard, "Status des Offshore-
# Windenergieausbaus in Deutschland, Jahr 2024", turbines with grid feed-in):
OFFSHORE_BALTIC_MW = 1831  # Mecklenburg-Vorpommern
OFFSHORE_NORTHSEA_MW = 7391  # Lower Saxony 5,257 + Schleswig-Holstein 2,135
# Connection buses east of this longitude are on the Baltic coast (Lubmin, Rostock), the rest on the
# North Sea coast (Lower Saxony, Schleswig-Holstein west coast).
BALTIC_EAST_OF_LON = 10.0


def relocate_offshore(n: pypsa.Network) -> None:
    """Keep the German offshore total, set the Baltic share to the published one and scale every
    German offshore generator (all vintages) pro rata within its sea."""
    g = n.generators.index[n.generators.carrier.str.startswith("offwind")
                           & (n.generators.bus.map(n.buses.country) == "DE")]
    if g.empty:
        return
    baltic = n.buses.x[n.generators.bus[g]].values > BALTIC_EAST_OF_LON
    p_nom = n.generators.p_nom[g]
    total = p_nom.sum()
    share = OFFSHORE_BALTIC_MW / (OFFSHORE_BALTIC_MW + OFFSHORE_NORTHSEA_MW)
    scale = pd.Series(1.0, index=g)
    scale[baltic] = share * total / p_nom[baltic].sum()
    scale[~baltic] = (1 - share) * total / p_nom[~baltic].sum()
    for attr in ("p_nom", "p_nom_min", "p_nom_max"):
        col = n.generators.loc[g, attr]
        finite = col.abs() < float("inf")
        n.generators.loc[g[finite], attr] = col[finite] * scale[finite]


# --- M2: availability curves per wind technology (and season) -------------------------------------
# p_max_pu_cal = f(p_max_pu), element-wise for every German onwind and offwind generator. f is
# monotone piecewise-linear, fitted to the TSO day-ahead wind forecast (before curtailment) of 2025
# without September by workshop/interchange/2026-12-11_wind-calibration/fit_wind.py, with the
# settings in workshop/wind_fit.yaml. A curve applies to the hours whose month (UTC) is listed in
# its `months` column (one curve for the year, or a winter and a summer curve).
WIND_CURVES = Path(__file__).with_name("wind_calibration.csv")


def apply_wind_curves(n: pypsa.Network) -> None:
    curves = pd.read_csv(WIND_CURVES)
    if "months" not in curves:  # older file: one curve per technology
        curves["months"] = " ".join(str(m) for m in range(1, 13))
    de = n.generators.bus.map(n.buses.country) == "DE"
    for (carrier, months), c in curves.groupby(["carrier", "months"]):
        g = n.generators.index[de & n.generators.carrier.str.startswith(carrier)]
        g = g.intersection(n.generators_t.p_max_pu.columns)
        rows = n.snapshots[n.snapshots.month.isin([int(m) for m in str(months).split()])]
        if g.empty or rows.empty:
            continue
        p = n.generators_t.p_max_pu.loc[rows, g].to_numpy()
        n.generators_t.p_max_pu.loc[rows, g] = np.clip(np.interp(p, c.x, c.y), 0.0, 1.0)


# --- B1 (M3b): no grid-caused solar curtailment --------------------------------------------------
# Group decision after M1: transmission system operators curtail wind, not solar; solar is curtailed
# by distribution grid operators, which the observed series does not contain and the model has no
# grid for. In the grid run German solar therefore gets a marginal cost of -1000 EUR/MWh, so it is
# curtailed only as a last resort (plan D_auftrag_autonom.md, B1; fallback -200 if numerically
# unstable). The market run is unchanged, so market-side solar curtailment stays as before.
SOLAR_GRID_MARGINAL_COST = -1000.0  # EUR/MWh


def protect_solar_in_grid_run(n: pypsa.Network, variant: str) -> None:
    if variant != "grid":
        return
    de = n.generators.bus.map(n.buses.country) == "DE"
    solar = de & n.generators.carrier.str.startswith("solar")
    n.generators.loc[solar, "marginal_cost"] = SOLAR_GRID_MARGINAL_COST
    if not n.generators_t.marginal_cost.empty:
        cols = n.generators_t.marginal_cost.columns.intersection(n.generators.index[solar])
        n.generators_t.marginal_cost.drop(columns=cols, inplace=True)


def calibrate(n: pypsa.Network, variant: str, config: dict) -> None:
    """
    Adjust the network before it is solved.

    Parameters
    ----------
    n : pypsa.Network
        One week of 2025 plus lead-in days, hourly, fleet and grid fixed.
    variant : str
        "grid" (all line limits) or "market" (Germany and Luxembourg will be
        merged into one price zone right after this function returns).
    config : dict
        The full workflow configuration.
    """
    relocate_offshore(n)
    apply_wind_curves(n)
    protect_solar_in_grid_run(n, variant)

    # Examples (remove the comment sign to try one):
    #
    # Gas price of 2025 instead of the model's default assumption:
    # gas = n.generators.carrier.isin(["CCGT", "OCGT"])
    # n.generators.loc[gas, "marginal_cost"] += (36.0 - 42.9) / n.generators.efficiency[gas]
    #
    # Let lines be loaded to 100 % instead of 70 %:
    # n.lines.s_max_pu = 1.0
