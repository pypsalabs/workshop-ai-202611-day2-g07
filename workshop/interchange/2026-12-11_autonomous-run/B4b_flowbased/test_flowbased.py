# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
#
# SPDX-License-Identifier: MIT
"""
Offline test of B4b (workshop/flowbased.py), market run of one training week.

Same order as scripts/backcast/solve_week.py: cut_week -> prepare_dispatch -> calibrate(n, "market")
(B2, B2a, B3, B4 as switched on in workshop/calibration.py) -> prepare_flowbased -> drop_unused ->
merge_price_zone -> create_model -> hook steps (fix_constraints_to_bounds, add_ntc_limits,
add_flowbased_constraints) -> solve. Checks feasibility, run time, number of constraints, PTDF
plausibility, GSK sums and RAM >= minRAM * Fmax; reports the largest constraint violation after the
solve, binding CNE hours, net positions and load shedding. No scores, nothing compared with observed
data, nothing written outside this folder. Weather and load of the week are network inputs.

Run from the repository root:
    pixi run python workshop/interchange/2026-12-11_autonomous-run/B4b_flowbased/test_flowbased.py \
        [--week 2025-06-23] [--solver highs|copt]
"""

import argparse
import importlib.util
import json
import resource
import sys
import time
from pathlib import Path

import numpy as np
import pandas as pd
import pypsa
import yaml

ROOT = Path(__file__).resolve().parents[4]
OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))

from scripts.backcast.solve_week import (  # noqa: E402
    cut_week,
    drop_unused,
    merge_price_zone,
    prepare_dispatch,
)


def load(path, name=None):
    spec = importlib.util.spec_from_file_location(Path(path).stem + "_t", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod if name is None else getattr(mod, name)


def mem_gb():
    return resource.getrusage(resource.RUSAGE_SELF).ru_maxrss / 1024**2


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--week", default="2025-06-23")
    ap.add_argument("--solver", default="highs", choices=["highs", "copt"])
    args = ap.parse_args()
    if args.week >= "2025-09-08" and args.week <= "2025-09-22":
        raise SystemExit("no September test-week windows in this test")

    cfg = yaml.safe_load(open(ROOT / "config/config.backcast.yaml"))
    bc, solving = cfg["backcast"], cfg["solving"]
    fb = load(ROOT / "workshop/flowbased.py")
    calibrate = load(ROOT / "workshop/calibration.py", "calibrate")
    hook = load(ROOT / "data/custom_extra_functionality.py")
    res = {"week": args.week, "solver": args.solver}
    t0 = time.time()

    n = pypsa.Network(ROOT / "resources/de-backcast-2025/networks/backcast_2025.nc")
    cut_week(n, args.week, bc["lead_in_days"], bc["timezone"])
    prepare_dispatch(n, bc["load_shedding_cost"])
    calibrate(n, "market", cfg)  # B4 writes n.meta["b4_ntc"] (market run)
    lines0, buses0 = n.lines.copy(), n.buses.copy()
    t1 = time.time()
    fb.prepare_flowbased(n)
    res["t_prepare_s"] = round(time.time() - t1, 2)
    ds = n._backcast_fb
    zone = buses0.country.replace({"DE": "DE-LU", "LU": "DE-LU"})

    # ---------------- checks on the domain (before the solve)
    chk = {}
    # nodal PTDF recomputed for checks: KCL, signs
    m0 = pypsa.Network()
    b_ac = buses0[buses0.carrier == "AC"]
    m0.add("Bus", b_ac.index, v_nom=b_ac.v_nom, carrier="AC", country=b_ac.country)
    m0.add("Line", lines0.index, bus0=lines0.bus0, bus1=lines0.bus1, x=lines0.x, r=lines0.r,
           s_nom=lines0.s_nom)
    ptdf_n, topo = fb.nodal_ptdf(m0)
    ac = ptdf_n.columns
    K = np.zeros((len(ac), len(lines0)))  # incidence, +1 at bus0
    K[ac.get_indexer(lines0.bus0), np.arange(len(lines0))] = 1
    K[ac.get_indexer(lines0.bus1), np.arange(len(lines0))] = -1
    m0.determine_network_topology()
    sub = m0.buses.sub_network[ac]
    slack = {s: b for s in sub.unique() for b in topo["slack_buses"] if sub[b] == s}
    expect = np.eye(len(ac))
    for j, b in enumerate(ac):
        if sub[b] in slack:
            expect[ac.get_loc(slack[sub[b]]), j] -= 1
        else:
            expect[j, j] = 0  # isolated bus: no branch, no flow
    chk["kcl_max_err"] = float(np.abs(K @ ptdf_n.values - expect).max())
    own = np.array([ptdf_n.at[l, lines0.bus0[l]] - ptdf_n.at[l, lines0.bus1[l]] for l in lines0.index])
    chk["ptdf_bus0_to_bus1_min"] = float(own.min())  # in (0, 1]: flow bus0->bus1 for a bus0->bus1 transfer
    chk["ptdf_bus0_to_bus1_max"] = float(own.max())
    chk["ptdf_abs_max"] = float(np.abs(ptdf_n.values).max())
    chk["ptdf_equal_to_prepare"] = bool(
        np.allclose(ptdf_n.loc[ds.cne.values].values, ds.ptdf_n.values, atol=1e-9))
    # PTDF row sums: sum over the buses of a sub-network of PTDF[l, b] * 1 MW is the flow when every bus
    # injects 1 MW and the slack takes all of it out; reported as information only
    chk["ptdf_row_sum_range"] = [float(ptdf_n.sum(axis=1).min()), float(ptdf_n.sum(axis=1).max())]
    gsum = ds.gsk.groupby(ds.bus_zone).sum("bus")
    chk["gsk_sum_max_dev"] = float(np.abs(gsum - 1).max())
    fmax = ds.fmax
    chk["ram_pos_over_minram_min"] = float((ds.ram_pos / (fb.MIN_RAM * fmax)).min())
    chk["ram_neg_over_minram_min"] = float((ds.ram_neg / (fb.MIN_RAM * fmax)).min())
    chk["share_ram_at_minram_pos"] = float((ds.ram_pos <= fb.MIN_RAM * fmax * (1 + 1e-9)).mean())
    chk["share_ram_at_minram_neg"] = float((ds.ram_neg <= fb.MIN_RAM * fmax * (1 + 1e-9)).mean())
    chk["f0_abs_over_fmax_max"] = float((np.abs(ds.f0) / fmax).max())
    # sign check 2.5: export DE-LU -> FR raises flow on DE-FR lines towards FR
    c = fb.coefficients(ds)
    signs = {}
    for l in ds.cne.values:
        z0, z1 = zone[lines0.bus0[l]], zone[lines0.bus1[l]]
        if {z0, z1} == {"DE-LU", "FR"}:
            d = (ds.ptdf_z.sel(cne=l, zone="DE-LU") - ds.ptdf_z.sel(cne=l, zone="FR"))
            towards_fr = d if z1 == "FR" else -d
            signs[str(l)] = [float(towards_fr.min()), float(towards_fr.max())]
    chk["de_to_fr_on_de_fr_lines_min_max"] = signs
    res["checks"] = chk
    res["n_cne_a"], res["n_cne_b"] = n.meta["b4b"]["n_cne_a"], n.meta["b4b"]["n_cne_b"]
    res["meta_b4b"] = n.meta["b4b"]
    res["meta_b4_ntc"] = n.meta["b4_ntc"]

    # ---------------- model as in solve_week (market)
    drop_unused(n)
    merge_price_zone(n, bc["price_zone"])
    res["lines_left_in_market_run"] = int(len(n.lines))
    t2 = time.time()
    m = n.optimize.create_model(transmission_losses=solving["options"]["transmission_losses"])
    rows_before = m.constraints.ncons
    moved = hook.fix_constraints_to_bounds(m)
    hook.add_ntc_limits(n, n.snapshots)
    rows_ntc = m.constraints.ncons
    fb.add_flowbased_constraints(n, n.snapshots)
    res["rows_model"] = int(rows_before)
    res["rows_moved_to_bounds"] = int(moved)
    res["rows_fb"] = int(m.constraints.ncons - rows_ntc)
    res["rows_total"] = int(m.constraints.ncons)
    res["nnz_fb_upper"] = int((m.constraints["FB-cne-upper"].coeffs != 0).sum())
    res["vars_total"] = int(m.variables.nvars)
    res["t_build_s"] = round(time.time() - t2, 2)
    m._solver_dir = OUT / "solver_tmp"
    m._solver_dir.mkdir(exist_ok=True)
    opts = solving["solver_options"][f"{args.solver}-backcast"]
    t3 = time.time()
    status, cond = n.optimize.solve_model(solver_name=args.solver, solver_options=opts,
                                          log_fn=str(OUT / f"solver_{args.solver}.log"))
    res["t_solve_s"] = round(time.time() - t3, 2)
    res["status"], res["condition"] = status, cond
    for f in m._solver_dir.glob("*"):
        f.unlink()
    m._solver_dir.rmdir()

    # ---------------- after the solve
    if status == "ok":
        p = n.links_t.p0
        names = [str(k) for k in ds.link.values]
        flow = np.einsum("tln,tn->tl", c.sel(name=names).values, p[names].values)
        vu = flow - ds.ram_pos.values
        vl = -ds.ram_neg.values - flow
        res["fb_max_violation_mw"] = float(max(vu.max(), vl.max()))
        bind = (np.abs(vu) < 1e-3) | (np.abs(vl) < 1e-3)
        res["fb_binding_share"] = float(bind.mean())
        top = pd.Series(bind.sum(axis=0), index=ds.cne.values).sort_values(ascending=False)
        res["fb_top10_binding_cne_hours"] = {str(k): int(v) for k, v in top.head(10).items()}
        dual_u = m.constraints["FB-cne-upper"].dual
        res["fb_hours_with_nonzero_dual"] = int(((np.abs(dual_u) > 1e-6).any("cne")).sum())
        # NP per zone, from the exchange and DC links (2.10)
        z0, z1 = ds.link_z0.values, ds.link_z1.values
        npz = pd.DataFrame(0.0, index=n.snapshots, columns=ds.zone.values)
        for k, a, b in zip(names, z0, z1):
            npz[a] += p[k]
            npz[b] -= p[k]
        npz.to_csv(OUT / f"net_positions_{args.week}.csv")
        res["np_sum_abs_max"] = float(npz.sum(axis=1).abs().max())
        res["np_de_lu_mw"] = {"min": float(npz["DE-LU"].min()), "mean": float(npz["DE-LU"].mean()),
                              "max": float(npz["DE-LU"].max())}
        for border, b in n.meta["b4_ntc"]["borders"].items():
            e = sum(s * p[k] for k, s in b["links"].items())
            res[f"ntc_{border}_max_violation_mw"] = float(
                max((e - b["export_mw"]).max(), (-b["import_mw"] - e).max()))
        ls = n.generators.index[n.generators.carrier == "load shedding"]
        res["load_shedding_mwh"] = float(n.generators_t.p[ls].sum().sum())
        res["objective"] = float(n.objective)
        ds.to_netcdf(OUT / f"flowbased_domain_{args.week}.nc")
    res["t_total_s"] = round(time.time() - t0, 1)
    res["max_rss_gb"] = round(mem_gb(), 2)
    (OUT / f"test_result_{args.week}_{args.solver}.json").write_text(json.dumps(res, indent=1, default=str))
    print(json.dumps({k: v for k, v in res.items() if not k.startswith("meta")}, indent=1, default=str))


if __name__ == "__main__":
    main()
