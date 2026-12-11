# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT
"""
Cut one week out of the 2025 network and solve its dispatch.

The week (wildcard ``week``, the date of its Monday) runs Monday to Sunday in
local time. A few lead-in days are solved in front of it so that storage
levels at the start of the week are not arbitrary; they are not scored.

Two variants (wildcard ``variant``):

``market``
    The countries in ``backcast: price_zone`` are merged into one price zone:
    all lines inside the zone are replaced by links of unlimited capacity.
    This is what the day-ahead market sees.
``grid``
    With ``backcast: redispatch: enable``, a redispatch of the solved market
    run, as transmission operators do it: generators outside the price zone,
    links that leave it and all storage units keep their market schedule;
    plants inside the zone may deviate at their marginal cost, renewables only
    at an extra cost per carrier (``curtailment_cost``). Injections abroad may
    still change at ``countertrade_cost``, so that every market result can be
    redispatched. Lines that do not touch the zone have no limit: congestion
    abroad is not what German operators redispatch.
    Without ``redispatch: enable``: the network as built, with every line
    limit, solved on its own.

Before the solve, ``calibrate(n, variant, config)`` from the file named in
``backcast: calibration`` is applied (default ``workshop/calibration.py``).
This is where groups put their changes to the network.

Nothing is built or expanded. Annual constraints (such as a CO2 cap) are
dropped because they have no meaning for a single week; CO2 is priced through
marginal costs instead. Storage is cyclic over the solved window.
"""

import importlib.util
import logging
from pathlib import Path

import pandas as pd
import pypsa
import xarray as xr

from scripts._helpers import configure_logging, set_scenario_config
from scripts.backcast.common import week_window
from scripts.cluster_network import copperplate_buses

logger = logging.getLogger(__name__)


def cut_week(n: pypsa.Network, week: str, lead_in_days: int, timezone: str) -> None:
    """Keep only the snapshots of the week and its lead-in days."""
    start, _, end = week_window(week, lead_in_days, timezone)
    sns = n.snapshots[(n.snapshots >= start) & (n.snapshots < end)]
    expected = int((end - start) / (n.snapshots[1] - n.snapshots[0]))
    if len(sns) != expected:
        raise ValueError(
            f"Week {week} needs {expected} snapshots from {start} to {end}, "
            f"but the network has only {len(sns)} of them."
        )
    n.set_snapshots(sns)
    n.snapshot_weightings.loc[:, :] = 1.0


def prepare_dispatch(n: pypsa.Network, load_shedding_cost: float) -> None:
    """Dispatch-only set-up for a short window."""
    # no investment
    for c, attr in (
        ("Generator", "p_nom"),
        ("StorageUnit", "p_nom"),
        ("Link", "p_nom"),
        ("Line", "s_nom"),
        ("Store", "e_nom"),
    ):
        df = n.static(c)
        if df[f"{attr}_extendable"].any():
            raise ValueError(f"{c} has extendable units; run adjust_fleet on a frozen network.")

    # annual limits do not apply to one week
    n.remove("GlobalConstraint", n.global_constraints.index)

    # storage ends the window where it started
    n.storage_units["cyclic_state_of_charge"] = True
    n.stores["e_cyclic"] = True

    # keeps every hour feasible; shows up as a price spike if used
    buses = n.loads.bus.unique()
    if "load shedding" not in n.carriers.index:
        n.add("Carrier", "load shedding", color="#dd2e23", nice_name="Load shedding")
    n.add(
        "Generator",
        buses,
        suffix=" load shedding",
        bus=buses,
        carrier="load shedding",
        p_nom=1e6,
        marginal_cost=load_shedding_cost,
    )


def drop_unused(n: pypsa.Network) -> None:
    """Remove components without capacity; they only enlarge the problem."""
    for c, attr in (("Generator", "p_nom"), ("Link", "p_nom"), ("Store", "e_nom")):
        df = n.static(c)
        unused = df.index[df[attr] == 0]
        n.remove(c, unused)
        logger.info(f"Dropped {len(unused)} {c} components without capacity.")
    empty = n.buses.index.difference(
        pd.concat(
            [n.static(c)[col] for c in n.one_port_components for col in ["bus"]]
            + [n.static(c)[col] for c in n.branch_components for col in ["bus0", "bus1"]]
        )
    )
    n.remove("Bus", empty)


def merge_price_zone(n: pypsa.Network, countries: list[str]) -> None:
    """Replace all lines inside the zone by unlimited links (one price zone)."""
    buses = n.buses.index[n.buses.country.isin(countries) & (n.buses.carrier == "AC")]
    lines_before = len(n.lines)
    copperplate_buses(n, [list(buses)])
    logger.info(
        f"Merged {len(buses)} buses of {countries} into one price zone; "
        f"{lines_before - len(n.lines)} lines replaced."
    )


def apply_redispatch(n: pypsa.Network, market: pypsa.Network, price_zone: list[str], rd: dict):
    """
    Set up the grid run as a redispatch of the solved market run `market`.

    Returns a function of the linopy model that holds the storage units to
    their market schedule.
    """
    in_zone = n.buses.country.isin(price_zone)
    if not market.snapshots.equals(n.snapshots):
        raise ValueError("Market and grid run cover different snapshots.")
    missing = n.generators.index.difference(market.generators.index)
    if not missing.empty:
        raise ValueError(f"Generators missing in the market run: {list(missing[:5])}")

    # generators outside the zone: market schedule
    gens = n.generators.index[~n.generators.bus.map(in_zone)]
    pu = (market.generators_t.p[gens] / n.generators.p_nom[gens]).fillna(0.0)
    for attr in ("p_max_pu", "p_min_pu"):
        df = n.generators_t[attr].drop(columns=gens, errors="ignore")
        n.generators_t[attr] = pd.concat([df, pu], axis=1)

    # links that leave the zone or lie outside it (HVDC): market schedule
    links = n.links.index[
        ~(n.links.bus0.map(in_zone) & n.links.bus1.map(in_zone))
        & n.links.index.isin(market.links.index)
    ]
    pu = (market.links_t.p0[links] / n.links.p_nom[links]).fillna(0.0)
    for attr in ("p_max_pu", "p_min_pu"):
        df = n.links_t[attr].drop(columns=links, errors="ignore")
        n.links_t[attr] = pd.concat([df, pu], axis=1)

    # renewables in the zone: reducing them costs extra, per carrier
    cost = pd.Series(rd["curtailment_cost"], dtype=float)
    res = n.generators.index[
        n.generators.bus.map(in_zone) & n.generators.carrier.isin(cost.index)
    ]
    extra = n.generators.carrier[res].map(cost)
    n.generators.loc[res, "marginal_cost"] -= extra
    timevarying = n.generators_t.marginal_cost.columns.intersection(res)
    if not timevarying.empty:
        n.generators_t.marginal_cost[timevarying] -= extra[timevarying]

    # countertrading abroad: last resort before load shedding
    abroad = n.buses.index[~in_zone & (n.buses.carrier == "AC")]
    if "countertrade" not in n.carriers.index:
        n.add("Carrier", "countertrade")
    ct = rd["countertrade_cost"]
    n.add("Generator", abroad, suffix=" countertrade up", bus=abroad, carrier="countertrade",
          p_nom=1e5, marginal_cost=ct)
    n.add("Generator", abroad, suffix=" countertrade down", bus=abroad, carrier="countertrade",
          p_nom=1e5, p_min_pu=-1.0, p_max_pu=0.0, marginal_cost=-ct)

    # congestion abroad is not redispatched by German operators
    outside = n.lines.index[~n.lines.bus0.map(in_zone) & ~n.lines.bus1.map(in_zone)]
    n.lines.loc[outside, "s_max_pu"] = 1e3

    logger.info(
        f"Redispatch of the market run: {len(gens)} generators and {len(links)} links "
        f"held to their market schedule; extra curtailment cost on {len(res)} "
        f"renewable generators in the zone: {cost.to_dict()} EUR/MWh."
    )

    storage = n.storage_units.index.intersection(market.storage_units.index)
    schedule = market.storage_units_t.p[storage]

    def add_constraints(m, snapshots):
        if storage.empty:
            return
        target = xr.DataArray(
            schedule.loc[snapshots].values,
            coords={"snapshot": snapshots, "name": storage},
            dims=["snapshot", "name"],
        )
        d = m.variables["StorageUnit-p_dispatch"].sel(name=storage)
        s = m.variables["StorageUnit-p_store"].sel(name=storage)
        m.add_constraints(d - s == target, name="StorageUnit-market-schedule")

    return add_constraints


def load_function(path: str, name: str):
    """Load the function `name` from the Python file at `path`."""
    spec = importlib.util.spec_from_file_location(Path(path).stem, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return getattr(module, name)


if __name__ == "__main__":
    if "snakemake" not in globals():
        from scripts._helpers import mock_snakemake

        snakemake = mock_snakemake("solve_week", week="2025-01-06", variant="grid")
    configure_logging(snakemake)
    set_scenario_config(snakemake)

    params = snakemake.params
    solving = params.solving
    week, variant = snakemake.wildcards.week, snakemake.wildcards.variant

    n = pypsa.Network(snakemake.input.network)
    cut_week(n, week, params.lead_in_days, params.timezone)
    prepare_dispatch(n, params.load_shedding_cost)
    if snakemake.input.calibration:
        calibrate = load_function(snakemake.input.calibration, "calibrate")
        calibrate(n, variant, snakemake.config)
    drop_unused(n)
    extra_constraints = []
    if variant == "market":
        merge_price_zone(n, params.price_zone)
    elif snakemake.input.market:
        market = pypsa.Network(snakemake.input.market)
        extra_constraints.append(
            apply_redispatch(n, market, params.price_zone, params.redispatch)
        )

    hook = (
        load_function(
            snakemake.input.custom_extra_functionality, "custom_extra_functionality"
        )
        if snakemake.input.custom_extra_functionality
        else None
    )

    def extra_functionality(n, snapshots):
        if hook is not None:
            hook(n, snapshots, snakemake)
        for add in extra_constraints:
            add(n.model, snapshots)

    solver_name = solving["solver"]["name"]
    solver_options = solving["solver_options"][solving["solver"]["options"]]
    status, condition = n.optimize(
        solver_name=solver_name,
        extra_functionality=extra_functionality,
        transmission_losses=solving["options"]["transmission_losses"],
        solver_options=solver_options,
        log_fn=snakemake.log.solver,
    )
    if status != "ok" or condition != "optimal":
        raise RuntimeError(f"Week {week} ({variant}) did not solve: {status}, {condition}")

    n.meta = dict(n.meta, backcast=dict(week=week, variant=variant))
    n.export_to_netcdf(snakemake.output.network)
