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
# Group decision after M1: transmission system operators curtail wind, not solar. Since C2 this is
# part of the redispatch in the grid run (config `backcast: redispatch: curtailment_cost`, solar
# 1000 EUR/MWh on top of the market dispatch) instead of a grid-only marginal cost here, so that
# everything in calibrate() is the same in both runs and grid minus market measures the grid only.


# --- B2 (M4.1): running costs from 2025 fuel and CO2 prices of the month before the week -----------
# marginal_cost = fuel / efficiency + VOM + CO2 price * CO2 intensity / efficiency, for every thermal
# generator in every country, efficiency per generator as in the network. Prices are those of the
# month before the week's Monday (known before the auction; test week -> August 2025). Fuel and CO2:
# workshop/fuel_prices_2025.csv (copy of interchange/2026-12-11_plant-costs, World Bank Pink Sheet +
# ECB FX, EEX primary auctions, lignite mining cost Fraunhofer ISE 2024). Carriers without a price
# there keep the fuel price of the cost database. VOM (EUR/MWh_el), CO2 intensity (t/MWh_th) and
# cost-database fuel (EUR/MWh_th): resources/de-backcast-2025/costs_2025_processed.csv, columns VOM,
# CO2 intensity, fuel (technology rows CCGT, OCGT, coal, lignite, oil, nuclear, biomass, waste).
FUEL_PRICES = Path(__file__).with_name("fuel_prices_2025.csv")
THERMAL_COSTS = {  # carrier: (price item in FUEL_PRICES or None, VOM, CO2 intensity, database fuel)
    "CCGT": ("gas", 5.744, 0.198, 42.9003),
    "OCGT": ("gas", 6.0111, 0.198, 42.9003),
    "coal": ("coal", 4.1005, 0.3361, 7.8202),
    "lignite": ("lignite", 4.1005, 0.4069, 7.9423),
    "oil": ("oil", 8.0148, 0.2571, 43.0008),
    "nuclear": (None, 4.459, 0.0, 7.4536),
    "biomass": (None, 0.0, 0.0, 9.3506),
    "waste": (None, 35.9309, 0.2571, 0.0),
}


def week_monday(n: pypsa.Network) -> pd.Timestamp:
    """Monday (local date) of the solved week: snapshots start two lead-in days before it."""
    first = n.snapshots[0].tz_localize("UTC").tz_convert("Europe/Berlin")
    return (first + pd.Timedelta(days=2)).normalize().tz_localize(None)


def month_prices(n: pypsa.Network) -> tuple[dict, str]:
    prices = pd.read_csv(FUEL_PRICES)
    month = str(week_monday(n).to_period("M") - 1)
    rows = prices[(prices.season == month) & prices.group.isin(["fuel", "co2"])].dropna(subset=["value"])
    return dict(zip(rows["item"], rows["value"].astype(float))), month


def set_running_costs(n: pypsa.Network) -> None:
    p, month = month_prices(n)
    if "co2" not in p:
        raise ValueError(f"no CO2 price for {month} in {FUEL_PRICES}")
    for carrier, (item, vom, co2_int, db_fuel) in THERMAL_COSTS.items():
        g = n.generators.index[n.generators.carrier == carrier]
        if g.empty:
            continue
        fuel = p.get(item, db_fuel) if item else db_fuel
        eff = n.generators.efficiency[g]
        n.generators.loc[g, "marginal_cost"] = fuel / eff + vom + p["co2"] * co2_int / eff


# --- B3 (M4.1): cost steps within a node -------------------------------------------------------------
# Each German lignite, coal and CCGT generator is one block per node with one efficiency. B3 splits it
# into parts with their own efficiency (and thus marginal cost via set_running_costs), keeping the
# node total p_nom (shares of the plant list, so the fleet scaling stays). Method fixed in
# interchange/2026-12-11_autonomous-run/method_B3_B6/METHOD.md section 1. Plant list: DE rows of
# resources/de-backcast-2025/powerplants.csv for the three carriers, copied to powerplants_de_b3.csv.
# Alternatives in fixed order: "classes" (national efficiency terciles of plants >= 50 MW, one part
# per non-empty class and node) and "units" (one part per plant >= 50 MW); both plus a "rest" part.
B3_VARIANT = "classes"  # "classes" | "units" | None (off)
B3_PLANTS = Path(__file__).with_name("powerplants_de_b3.csv")
B3_MIN_UNIT_MW = 50.0
B3_EFF_RANGE = (0.25, 0.65)
B3_FALLBACK_EFF = {"lignite": 0.33, "coal": 0.356, "CCGT": 0.57}  # costs_2025_processed.csv
B3_FUELTYPE = {"Lignite": "lignite", "Hard Coal": "coal", "Natural Gas": "CCGT"}


def split_cost_steps(n: pypsa.Network, variant: str | None = B3_VARIANT) -> None:
    if variant is None:
        return
    pp = pd.read_csv(B3_PLANTS, index_col=0)
    pp["carrier"] = pp.Fueltype.map(B3_FUELTYPE)
    pp = pp[pp.carrier.notna() & ((pp.carrier != "CCGT") | (pp.Technology == "CCGT"))]
    pp["gen"] = pp.bus + " " + pp.carrier
    lo, hi = B3_EFF_RANGE
    pp["valid"] = pp.Efficiency.between(lo, hi)
    pp["big"] = (pp.Capacity >= B3_MIN_UNIT_MW) & pp.valid
    pp["eff"] = pp.Efficiency.where(pp.valid, pp.carrier.map(B3_FALLBACK_EFF))
    if variant == "classes":
        q = {c: np.quantile(s.Efficiency, [1 / 3, 2 / 3]) for c, s in pp[pp.big].groupby("carrier")}
        def part(r):
            if not r.big:
                return "rest"
            q1, q2 = q[r.carrier]
            return "K1" if r.Efficiency <= q1 else ("K2" if r.Efficiency <= q2 else "K3")
    elif variant == "units":
        def part(r):
            return f"u{r.name}" if r.big else "rest"
    else:
        raise ValueError(f"unknown B3 variant {variant}")
    pp["part"] = pp.apply(part, axis=1)

    de = n.generators.bus.map(n.buses.country) == "DE"
    gens = n.generators.index[de & n.generators.carrier.isin(B3_FUELTYPE.values())]
    new_tv: dict[str, dict[str, np.ndarray]] = {}
    for gen in gens.intersection(pp.gen.unique()):
        plants = pp[pp.gen == gen]
        if not plants.big.any():
            continue  # only small or unknown plants: unchanged
        static = n.generators.loc[gen]
        share = plants.groupby("part").Capacity.sum() / plants.Capacity.sum()
        eff = plants.groupby("part").apply(lambda s: np.average(s.eff, weights=s.Capacity))
        tv = {a: df[gen] for a, df in n.generators_t.items()
              if isinstance(df, pd.DataFrame) and gen in df.columns}
        for p, sh in share.items():
            name = f"{gen} {p}"
            attrs = static.to_dict()
            for a in ("p_nom", "p_nom_min", "p_nom_max"):
                if np.isfinite(attrs.get(a, np.nan)):
                    attrs[a] = attrs[a] * sh
            attrs["efficiency"] = eff[p]
            n.add("Generator", name, **{k: v for k, v in attrs.items() if k in n.generators.columns
                                        and k not in ("sub_network",)})
            for a, s in tv.items():
                new_tv.setdefault(a, {})[name] = s.values
        n.remove("Generator", gen)
    for a, cols in new_tv.items():
        df = pd.DataFrame(cols, index=n.snapshots)
        n.generators_t[a] = pd.concat([n.generators_t[a].drop(columns=df.columns, errors="ignore"), df],
                                      axis=1)


# --- B2a: waste incineration is must-run (group decision G2) --------------------------------------
# Waste plants burn what is delivered and sell heat; they do not follow the power price. Every waste
# generator (all countries, both runs) therefore runs at its availability: p_min_pu = p_max_pu.
def waste_must_run(n: pypsa.Network) -> None:
    g = n.generators.index[n.generators.carrier == "waste"]
    if g.empty:
        return
    n.generators.loc[g, "p_min_pu"] = n.generators.loc[g, "p_max_pu"]
    tv = n.generators_t.p_max_pu.columns.intersection(g)
    if len(tv):
        n.generators_t.p_min_pu[tv] = n.generators_t.p_max_pu[tv]


# --- B4 (M5): published NTC per direction as a net-exchange limit, market run only -----------------
# Group decision G3, method_B4/METHOD.md section 1. Trade capacities limit the market, not the
# physics: the grid run keeps its lines (0.7) and takes over the market schedule via the redispatch
# (C2). For each German border with a published NTC (workshop/ntc_seasonal_2025.csv, copy of
# interchange/2026-12-11_ntc: CH 1146 out / 3867 in, ElCom 2025; DK 3500 both, Energistyrelsen 2025)
# the branches and their signs go to n.meta["b4_ntc"]; data/custom_extra_functionality.py adds
# -NTC_import <= sum(sign * flow) <= NTC_export for every snapshot. Other borders keep 0.7.
NTC_FILE = Path(__file__).with_name("ntc_seasonal_2025.csv")


def ntc_border_limits(n: pypsa.Network) -> None:
    ntc = pd.read_csv(NTC_FILE)
    ntc = ntc[(ntc.group == "ntc") & ntc.value.notna()]
    season = "winter" if week_monday(n).month in (10, 11, 12, 1, 2, 3) else "summer"
    ntc = ntc[ntc.season == season]
    c = n.buses.country
    borders = {}
    for x in sorted({i.split("-")[1] for i in ntc["item"]}):
        rows = ntc[ntc["item"] == f"DE-{x}"].set_index("quantity").value
        b = {"export_mw": float(rows[f"DE->{x}"]), "import_mw": float(rows[f"{x}->DE"]),
             "lines": {}, "links": {}}
        for comp, df in (("lines", n.lines), ("links", n.links)):
            c0, c1 = df.bus0.map(c), df.bus1.map(c)
            sel = ((c0 == "DE") & (c1 == x)) | ((c0 == x) & (c1 == "DE"))
            if comp == "links":
                sel &= df.carrier == "DC"
            b[comp] = {name: (1 if c0[name] == "DE" else -1) for name in df.index[sel]}
        if not b["lines"] and not b["links"]:
            raise ValueError(f"B4: no branch found on the border DE-{x}")
        borders[x] = b
    n.meta["b4_ntc"] = {"season": season, "borders": borders}


# Switches of the AUTO steps (merge with C1/C2: each step is re-solved in the order
# start -> B2 -> B4 -> B2a -> B3 ...; a step stays on once its run is done).
STEPS = {"B2": True, "B2a": True, "B4": True, "B3": True}


def calibrate(n: pypsa.Network, variant: str, config: dict) -> None:
    """
    Adjust the network before it is solved.

    Parameters
    ----------
    n : pypsa.Network
        One week of 2025 plus lead-in days, hourly, fleet and grid fixed.
    variant : str
        "grid" or "market". Keep every change the same in both runs: curtailment
        is scored as grid minus market. The grid run is set up as a redispatch of
        the market run in solve_week.py (config `backcast: redispatch`).
    config : dict
        The full workflow configuration.
    """
    relocate_offshore(n)
    apply_wind_curves(n)
    if STEPS["B3"]:
        split_cost_steps(n)  # before the costs: parts get their own efficiency
    if STEPS["B2"]:
        set_running_costs(n)
    if STEPS["B2a"]:
        waste_must_run(n)
    # B4 is the last step (method_B4 A139): trade limits of the market run only
    if STEPS["B4"] and variant == "market":
        ntc_border_limits(n)

    # Examples (remove the comment sign to try one):
    #
    # Gas price of 2025 instead of the model's default assumption:
    # gas = n.generators.carrier.isin(["CCGT", "OCGT"])
    # n.generators.loc[gas, "marginal_cost"] += (36.0 - 42.9) / n.generators.efficiency[gas]
    #
    # Let lines be loaded to 100 % instead of 70 %:
    # n.lines.s_max_pu = 1.0
