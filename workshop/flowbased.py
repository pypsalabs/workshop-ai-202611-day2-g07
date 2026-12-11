# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT
"""
B4b (AUTO run): hourly flow-based market coupling in the market run.

Method: workshop/interchange/2026-12-11_autonomous-run/method_B4/METHOD.md, section 2 (fixed before
any result). Two entry points:

``prepare_flowbased(n)``
    Called by ``calibrate()`` in the market run only, as the last step (after ``ntc_border_limits``,
    before ``merge_price_zone`` in solve_week.py). Computes the nodal PTDF of the full AC grid, hourly
    GSK from available generation, the zonal PTDF, the reference flow F0 from a zone-balanced
    forecast base case, the CNE list and the RAM (sections 2.3-2.9). Then turns every neighbouring
    zone into a copper plate and replaces each set of AC lines between two zones by one exchange link
    ``fb_<z0>_<z1>`` (section 2.8). The domain goes to ``n._backcast_fb`` (xarray.Dataset, not
    exported), small figures to ``n.meta["b4b"]``; ``n.meta["b4_ntc"]`` is rewritten to the exchange
    links (B4 stays active on DE-CH and DE-DK).
``add_flowbased_constraints(n, snapshots)``
    Called from the hook in data/custom_extra_functionality.py (market run only). Adds
    -RAM-_l(t) <= sum_k c[t,l,k] * p_k(t) <= RAM+_l(t) for every CNE l and snapshot t, with
    c = PTDF_z[l,z0] - PTDF_z[l,z1] (+ PTDF_n[l,b1] - PTDF_n[l,b0] for DC links), which equals
    sum_z PTDF_z[l,z] * NP_z + DC term (section 2.10).

No fitted parameters (section 5). Inputs are load, renewable availability, capacities and the grid of
the network as it is solved; no market result enters.
"""

import logging

import numpy as np
import pandas as pd
import pypsa
import xarray as xr

logger = logging.getLogger(__name__)

# --- fixed values (METHOD.md section 5) ------------------------------------------------------------
CORE = ["DE-LU", "AT", "BE", "CZ", "FR", "NL", "PL"]  # Core CCR zones (2.2)
ZONES = CORE + ["CH", "DK"]
MIN_RAM = 0.70  # Regulation (EU) 2019/943 Art. 16(8)
FRM = 0.10  # reliability margin (assumption A132, was A126)
CNE_THRESHOLD = 0.05  # zone-to-zone PTDF for internal CNE (assumption A133, was A127)
FMAX_PU = 0.7  # N-1 stand-in of the model
NON_CORE_PU = 0.7  # capacity of exchange links touching CH or DK: 0.7 * sum s_nom
RES_PREFIXES = ("onwind", "offwind", "solar", "ror")  # R_b in 2.6


def bus_zone(n: pypsa.Network) -> pd.Series:
    """Zone of every bus: country, LU in DE-LU."""
    return n.buses.country.replace({"DE": "DE-LU", "LU": "DE-LU"})


def nodal_ptdf(n: pypsa.Network) -> tuple[pd.DataFrame, dict]:
    """PTDF_n[line, AC bus] of the full AC grid (2.3), from PyPSA's sub_network.calculate_PTDF on a
    copy holding only the AC buses and lines (same reactances x_pu_eff; bus controls of n are not
    touched). Zero between sub-networks."""
    b = n.buses[n.buses.carrier == "AC"]
    lcols = ["bus0", "bus1", "x", "r", "s_nom", "type", "length", "num_parallel"]
    m = pypsa.Network()
    m.add("Bus", b.index, v_nom=b.v_nom, carrier="AC", country=b.country)
    m.add("Line", n.lines.index, **{c: n.lines[c] for c in lcols})
    m.calculate_dependent_values()
    m.determine_network_topology()
    ac = m.buses.index[m.buses.carrier == "AC"]
    ptdf = pd.DataFrame(0.0, index=m.lines.index, columns=ac)
    info = {"sub_networks": [], "slack_buses": []}
    subs = m.c.sub_networks.static
    for name, sn in subs.obj.items():
        if subs.at[name, "carrier"] != "AC":
            continue
        buses = m.buses.index[m.buses.sub_network == name]
        info["sub_networks"].append(
            {"name": str(name), "n_buses": int(len(buses)),
             "zones": sorted(set(bus_zone(m)[buses]))}
        )
        branches = sn.branches_i(active_only=True)
        if len(branches) == 0:
            continue
        sn.calculate_PTDF()
        info["slack_buses"].append(str(sn.slack_bus))
        lines = [b for c, b in branches if c == "Line"]
        if len(lines) != len(branches):
            raise ValueError("B4b: passive branches other than lines are not handled")
        ptdf.loc[lines, list(sn.buses_o)] = np.asarray(sn.PTDF)
    return ptdf, info


def available_generation(n: pypsa.Network, ac: pd.Index) -> tuple[pd.DataFrame, pd.DataFrame]:
    """A_b(t) and R_b(t) per AC bus (2.4, 2.6)."""
    g = n.generators[n.generators.carrier != "load shedding"]
    pmax = n.get_switchable_as_dense("Generator", "p_max_pu")[g.index].clip(lower=0.0)
    avail = pmax * g.p_nom
    res = g.carrier.str.startswith(RES_PREFIXES)
    R = avail.loc[:, res].T.groupby(g.bus[res]).sum().T.reindex(columns=ac, fill_value=0.0)
    A = avail.T.groupby(g.bus).sum().T.reindex(columns=ac, fill_value=0.0)
    s = n.storage_units[n.storage_units.carrier == "hydro"]
    if not s.empty:
        spmax = n.get_switchable_as_dense("StorageUnit", "p_max_pu")[s.index].clip(lower=0.0)
        A = A + (spmax * s.p_nom).T.groupby(s.bus).sum().T.reindex(columns=ac, fill_value=0.0)
    return A, R


def zone_shares(X: pd.DataFrame, zone: pd.Series) -> pd.DataFrame:
    """X_b(t) / sum_{b' in z} X_b'(t)."""
    tot = X.T.groupby(zone[X.columns]).sum().T
    return X / tot[zone[X.columns]].values


def prepare_flowbased(n: pypsa.Network) -> None:
    """Sections 2.3-2.9 of METHOD.md, then the topology change of 2.8. Market run only."""
    if "b4_ntc" not in n.meta:
        raise ValueError("B4b needs B4 (n.meta['b4_ntc']); METHOD.md section 4")
    zone = bus_zone(n)
    sns = n.snapshots

    # --- 2.3 nodal PTDF
    ptdf_n, topo = nodal_ptdf(n)
    ac = ptdf_n.columns
    zac = zone[ac]
    missing = set(ZONES) - set(zac)
    if missing or set(zac) - set(ZONES):
        raise ValueError(f"B4b: zones of the network differ from {ZONES}: {sorted(set(zac))}")

    # --- 2.4 GSK
    A, R = available_generation(n, ac)
    L = n.get_switchable_as_dense("Load", "p_set")
    L = L.T.groupby(n.loads.bus).sum().T.reindex(columns=ac, fill_value=0.0)
    A_z = A.T.groupby(zac).sum().T
    gsk = zone_shares(A, zac)
    fallback = (A_z <= 0).stack()
    n_fallback = int(fallback.sum())
    if n_fallback:  # zone and hour without available generation: load weighting
        gsk_load = zone_shares(L, zac)
        for t, z in fallback[fallback].index:
            b = zac.index[zac == z]
            gsk.loc[t, b] = gsk_load.loc[t, b]
    gsk = gsk.fillna(0.0)
    gsk_sum = gsk.T.groupby(zac).sum().T
    if not np.allclose(gsk_sum.values, 1.0, atol=1e-9):
        raise ValueError("B4b: GSK do not sum to 1 per zone and hour")

    # --- 2.5 zonal PTDF: PTDF_z[t, l, z] = sum_{b in z} PTDF_n[l, b] * GSK_b,z(t)
    zones = ZONES
    onehot = np.stack([(zac == z).values.astype(float) for z in zones], axis=1)  # (bus, zone)
    G = gsk.values  # (t, bus)
    ptdf_z_all = np.einsum("lb,tb,bz->tlz", ptdf_n.values, G, onehot)

    # --- 2.6 F0 from the zone-balanced base case
    C = A - R
    R_z, C_z, L_z = (X.T.groupby(zac).sum().T[zones] for X in (R, C, L))
    G0 = pd.DataFrame(0.0, index=sns, columns=ac)
    for z in zones:
        b = zac.index[zac == z]
        surplus = R_z[z] >= L_z[z]
        scale = (L_z[z] / R_z[z]).where(surplus, 0.0).fillna(0.0)
        fill = ((L_z[z] - R_z[z]) / C_z[z]).clip(upper=1.0).where(~surplus, 0.0).fillna(0.0)
        rest = (L_z[z] - R_z[z] - C_z[z]).clip(lower=0.0).where(~surplus, 0.0)
        G0[b] = np.where(
            surplus.values[:, None],
            R[b].values * scale.values[:, None],
            R[b].values + C[b].values * fill.values[:, None] + gsk[b].values * rest.values[:, None],
        )
    P0 = G0 - L
    imbalance = P0.T.groupby(zac).sum().T.abs().max().max()
    if imbalance > 1e-3:
        raise ValueError(f"B4b: base case not balanced per zone ({imbalance:.3g} MW)")
    F0_all = P0.values @ ptdf_n.values.T  # (t, line)

    # --- 2.7 CNE
    lines = n.lines
    z0, z1 = lines.bus0.map(zone), lines.bus1.map(zone)
    core0, core1 = z0.isin(CORE), z1.isin(CORE)
    cne_a = lines.index[core0 & core1 & (z0 != z1)]
    ptdf_z_mean = np.einsum("lb,b,bz->lz", ptdf_n.values, G.mean(axis=0), onehot)
    pz = pd.DataFrame(ptdf_z_mean, index=lines.index, columns=zones)[CORE]
    z2z = pz.max(axis=1) - pz.min(axis=1)  # = max over core pairs of |PTDF_za - PTDF_zb|
    cne_b = lines.index[core0 & (z0 == z1) & (z2z >= CNE_THRESHOLD)]
    cne = cne_a.append(cne_b)
    li = lines.index.get_indexer(cne)

    # --- 2.9 RAM
    fmax = lines.s_nom[cne].values * FMAX_PU
    F0 = F0_all[:, li]
    ram_pos = np.maximum(MIN_RAM * fmax, (1 - FRM) * fmax - F0)
    ram_neg = np.maximum(MIN_RAM * fmax, (1 - FRM) * fmax + F0)

    # --- 2.8 topology: neighbours to copper plates, AC lines between zones -> one link per zone pair
    from scripts.cluster_network import copperplate_buses

    dc = n.links.index[
        (n.links.carrier == "DC") & (n.links.bus0.map(zone) != n.links.bus1.map(zone))
    ]
    dc_internal = n.links.index[
        (n.links.carrier == "DC") & (n.links.bus0.map(zone) == n.links.bus1.map(zone))
    ]
    groups = [list(ac[(zac == z).values]) for z in ZONES if z != "DE-LU"]
    copperplate_buses(n, [g for g in groups if len(g) > 1])
    n.buses.drop(columns="zone", inplace=True)  # merge_price_zone sets it again

    cross = n.lines.index[n.lines.bus0.map(zone) != n.lines.bus1.map(zone)]
    if "fb_exchange" not in n.carriers.index:
        n.add("Carrier", "fb_exchange")
    link_zones, replaced = {}, {}
    pair = pd.Series(
        [(zone[n.lines.bus0[x]], zone[n.lines.bus1[x]]) for x in cross], index=cross
    )
    key = pair.map(lambda p: tuple(sorted(p)))
    for k in dict.fromkeys(key):  # first occurrence order
        members = list(key.index[key == k])
        first = members[0]
        za, zb = pair[first]
        name = f"fb_{za}_{zb}"
        core_pair = za in CORE and zb in CORE
        p_nom = float("inf") if core_pair else NON_CORE_PU * float(n.lines.s_nom[members].sum())
        n.add("Link", name, bus0=n.lines.bus0[first], bus1=n.lines.bus1[first],
              carrier="fb_exchange", p_nom=p_nom, p_min_pu=-1.0, efficiency=1.0)
        link_zones[name] = (za, zb)
        replaced[name] = members
    n.remove("Line", cross)

    # B4 on the exchange links (DE-CH, DE-DK keep the NTC; 2.8 item 2)
    for x, b in n.meta["b4_ntc"]["borders"].items():
        b["lines"] = {k: v for k, v in b["lines"].items() if k in n.lines.index}
        for name, (za, zb) in link_zones.items():
            if {za, zb} == {"DE-LU", x}:
                b["links"][name] = 1 if za == "DE-LU" else -1
        if not b["lines"] and not b["links"]:
            raise ValueError(f"B4b: no branch left on the NTC border DE-{x}")

    dc_zones = {k: (zone[n.links.bus0[k]], zone[n.links.bus1[k]]) for k in dc}
    all_links = list(link_zones) + list(dc)
    lz = {**link_zones, **dc_zones}
    ptdf_dc = (
        ptdf_n.loc[cne, n.links.bus1[dc]].values - ptdf_n.loc[cne, n.links.bus0[dc]].values
    )

    ds = xr.Dataset(
        {
            "ptdf_z": (("snapshot", "cne", "zone"), ptdf_z_all[:, li, :]),
            "ptdf_dc": (("cne", "dclink"), ptdf_dc),
            "ram_pos": (("snapshot", "cne"), ram_pos),
            "ram_neg": (("snapshot", "cne"), ram_neg),
            "f0": (("snapshot", "cne"), F0),
            "fmax": ("cne", fmax),
            "cne_type": ("cne", np.array(["a"] * len(cne_a) + ["b"] * len(cne_b))),
            "cne_z2z_mean": ("cne", z2z[cne].values),
            "link_z0": ("link", np.array([lz[k][0] for k in all_links])),
            "link_z1": ("link", np.array([lz[k][1] for k in all_links])),
            "link_is_dc": ("link", np.array([k in dc for k in all_links])),
            "gsk": (("snapshot", "bus"), gsk.values),
            "bus_zone": ("bus", zac.values.astype(str)),
            "ptdf_n": (("cne", "bus"), ptdf_n.loc[cne].values),
        },
        coords={"snapshot": sns, "cne": np.asarray(cne, dtype=str), "zone": zones,
                "dclink": np.asarray(dc, dtype=str), "link": np.asarray(all_links, dtype=str),
                "bus": np.asarray(ac, dtype=str)},
        attrs={"min_ram": MIN_RAM, "frm": FRM, "cne_threshold": CNE_THRESHOLD, "fmax_pu": FMAX_PU},
    )
    n._backcast_fb = ds
    n.meta["b4b"] = {
        "n_cne_a": int(len(cne_a)), "n_cne_b": int(len(cne_b)), "frm": FRM, "min_ram": MIN_RAM,
        "cne_threshold": CNE_THRESHOLD, "fmax_pu": FMAX_PU, "ac_sub_networks": topo["sub_networks"],
        "slack_buses": topo["slack_buses"], "gsk_fallback_hours": n_fallback,
        "exchange_links": {k: [link_zones[k][0], link_zones[k][1], replaced[k]] for k in link_zones},
        "dc_links": list(map(str, dc)), "dc_links_removed_inside_zone": list(map(str, dc_internal)),
    }
    logger.info(
        f"B4b: {len(cne_a)} cross-zonal + {len(cne_b)} internal CNE, {len(link_zones)} exchange "
        f"links replace {len(cross)} lines, {len(dc)} DC links, {len(topo['sub_networks'])} AC "
        f"sub-networks."
    )


def coefficients(ds: xr.Dataset) -> xr.DataArray:
    """c[snapshot, cne, name] of 2.10."""
    cols = []
    for k in ds.link.values:
        z0, z1 = str(ds.link_z0.sel(link=k).item()), str(ds.link_z1.sel(link=k).item())
        c = ds.ptdf_z.sel(zone=z0) - ds.ptdf_z.sel(zone=z1)
        if bool(ds.link_is_dc.sel(link=k)):
            c = c + ds.ptdf_dc.sel(dclink=k)
        cols.append(c.drop_vars(["zone", "dclink"], errors="ignore"))
    c = xr.concat(cols, dim=pd.Index(ds.link.values, name="name"))
    return c.transpose("snapshot", "cne", "name")


def add_flowbased_constraints(n: pypsa.Network, snapshots) -> None:
    """Flow-based domain per CNE and snapshot (METHOD.md 2.10), names FB-cne-upper/-lower."""
    m = n.model
    ds = n._backcast_fb.sel(snapshot=snapshots)
    names = [str(k) for k in ds.link.values]
    missing = set(names) - set(n.links.index)
    if missing:
        raise ValueError(f"B4b: exchange or DC links missing at solve time: {missing}")
    c = coefficients(ds)
    p = m.variables["Link-p"].sel(name=names)
    flow = (p * c).sum("name")
    m.add_constraints(flow <= ds.ram_pos, name="FB-cne-upper")
    m.add_constraints(flow >= -ds.ram_neg, name="FB-cne-lower")
    print(
        f"B4b: flow-based domain on {ds.sizes['cne']} CNE x {ds.sizes['snapshot']} snapshots, "
        f"{len(names)} links", flush=True,
    )


def write_flowbased_domain(n: pypsa.Network, path) -> None:
    """Copy of the domain for checking (METHOD.md 2.8 item 4); not a Snakemake output."""
    n._backcast_fb.to_netcdf(path)
