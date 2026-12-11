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

    # Examples (remove the comment sign to try one):
    #
    # Gas price of 2025 instead of the model's default assumption:
    # gas = n.generators.carrier.isin(["CCGT", "OCGT"])
    # n.generators.loc[gas, "marginal_cost"] += (36.0 - 42.9) / n.generators.efficiency[gas]
    #
    # Let lines be loaded to 100 % instead of 70 %:
    # n.lines.s_max_pu = 1.0
