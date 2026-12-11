"""M2c onshore option S6d (group decision G7): smoothed fleet power curve, METHOD.md section 12.

Run from the repo root (fit and CV only, no solve; writes only into cv/ of this folder):
    pixi run python workshop/interchange/2026-12-11_wind-timeseries/fit_ws_s6d.py
    (--plot-only redraws cv/S6d.png/.pdf from the CSVs and the fitted sigma, no refit of the folds)

Own file; imports cvlib and fit_ws_onshore (turbine, v_hub, weights) and fit_ws (reference CurveModel), changes
none of them. Settings: section `on_S6d` of ws_settings_onshore.yaml (switch `enabled`).

Formula (METHOD.md 12.2):
  v_hub,b(t) = wnd100m (80/100)^wnd_shear_exp                                  (as S6a)
  p_1(v)     = p_ref(min(v v_r,ref / v_r,on, v_r,ref)) for v < 25, 0 for v >= 25  (as S6a, v_r,on = 11.09 m/s)
  P_fleet(v; sigma) = E[p_1(v eps)], eps = exp(sigma Z - sigma^2/2), Z ~ N(0,1), E[eps] = 1
  cf_b(t) = P_fleet(v_hub,b(t); sigma), national = sum_b P_b cf_b(t)
No alpha, no wake, no availability, no 0.8855, no seasonal term. One parameter sigma in [0.05, 0.50].
Numerics: probabilists' Gauss-Hermite with 41 nodes, table 0 ... 40 m/s step 0.01, linear interpolation.
Checks (abort on failure): sigma = 1e-6 reproduces p_1 within 1e-3 (see NOTES for the cut-out grid cell) and
the S6a CV RMSE 3.8729 +- 0.0005 GW; reference f_on recomputed 2.3643 +- 0.001 GW.

Candidate S6d is checked directly against f_on with rule (a)-(d) of METHOD.md 2.3 (computation only; the
orchestrator decides). S6a is a reading-only reference. September is never in the data.
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import least_squares

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cvlib  # noqa: E402
import fit_ws  # noqa: E402
import fit_ws_onshore as fo  # noqa: E402
import matplotlib.pyplot as plt  # noqa: E402
import studystyle as st  # noqa: E402

S6D = fo.ON_SET["on_S6d"]
OUT = HERE / "cv"
TECH = "onwind"
NAME = "S6d"


class S6dModel:
    """Onshore fleet curve = S6a single-turbine curve folded with a mean-preserving lognormal spread."""

    def __init__(self, sample, vhub, P, name="S6d smoothed fleet curve (lognormal spread sigma)", fixed_sigma=None):
        self.y, self.vhub, self.P, self.name = sample.y(TECH), vhub, P, name
        self.V, self.Pn, _ = fo.on_reference_curve()
        self.vr_ref = fo.ON_SET["on_reference_turbine"]["v_rated_ref"]
        self.cut = fo.ON_SET["on_reference_turbine"]["cut_out"]
        self.vr, _ = fo.on_fleet_vr()
        self.lo, self.hi = map(float, S6D["sigma_range"])
        self.fixed = fixed_sigma
        z, w = np.polynomial.hermite_e.hermegauss(int(S6D["gauss_hermite_nodes"]))
        self.z, self.w = z, w / w.sum()  # weights of N(0,1); w.sum() = sqrt(2 pi)
        step, vmax = float(S6D["v_table_step"]), float(S6D["v_table_max"])
        self.vgrid = np.round(np.arange(0.0, vmax + step / 2, step), 10)
        self._cache = {}

    def p1(self, v):
        """Single-turbine curve of S6a (identical to OnChainModel.on_cf)."""
        v = np.asarray(v, float)
        x = np.minimum(v * (self.vr_ref / self.vr), self.vr_ref)
        p = np.interp(x, self.V, self.Pn, left=0.0, right=0.0)
        return np.where(v >= self.cut, 0.0, p)

    def table(self, sigma):
        key = float(sigma)
        if key not in self._cache:
            eps = np.exp(sigma * self.z - sigma ** 2 / 2)
            self._cache = {key: self.p1(self.vgrid[:, None] * eps[None, :]) @ self.w}
        return self._cache[key]

    def fleet(self, v, sigma):
        return np.interp(v, self.vgrid, self.table(sigma))

    def national(self, sigma, rows):
        vh = self.vhub[rows]
        return self.fleet(vh.ravel(), sigma).reshape(vh.shape) @ self.P

    def fit(self, train):
        if self.fixed is not None:
            return {"sigma": float(self.fixed), "sse_gw2": np.nan, "grid_start": np.nan}
        y = self.y[train]

        def res(x):
            return (self.national(float(x[0]), train) - y) / 1e3

        grid = np.linspace(self.lo, self.hi, int(S6D["grid_points"]))
        sse = [np.sum(res([g]) ** 2) for g in grid]
        g0 = float(grid[int(np.argmin(sse))])
        eps = 1e-9 * (self.hi - self.lo)
        r = least_squares(res, [np.clip(g0, self.lo + eps, self.hi - eps)], bounds=([self.lo], [self.hi]),
                          method="trf")
        return {"sigma": float(r.x[0]), "sse_gw2": 2 * float(r.cost), "grid_start": g0}

    def predict(self, params, rows):
        return self.national(params["sigma"], rows)

    def edges(self, params):
        if self.fixed is not None:
            return {}
        return {"sigma": cvlib.at_edge(params["sigma"], self.lo, self.hi)}

    def describe(self, params):
        return {"sigma": params["sigma"], "grid_start": params.get("grid_start", np.nan),
                "v_r_fleet": self.vr, "hub_height_m": fo.ON_SET["on_fleet"]["hub_height_m"],
                "specific_power_w_m2": fo.ON_SET["on_fleet"]["specific_power_w_m2"],
                "sse_train_gw2": params.get("sse_gw2", np.nan)}


# ---------------------------------------------------------------------------------------------------------
def checks(sample, vhub, P):
    """METHOD.md 12.2 numeric check: sigma ~ 0 reproduces p_1 and S6a. Aborts on failure."""
    m0 = S6dModel(sample, vhub, P, name="S6d check sigma=1e-6", fixed_sigma=float(S6D["check_sigma"]))
    dev = np.abs(m0.table(m0.fixed) - m0.p1(m0.vgrid))
    near_cut = np.abs(m0.vgrid - m0.cut) <= float(S6D["v_table_step"]) * 1.5
    dev_all, dev_off = dev.max(), dev[~near_cut].max()
    n_near = int((np.abs(vhub - m0.cut) <= 0.02).sum())
    full = np.ones(len(sample.sns), bool)
    a = fo.OnChainModel(sample, vhub, P, False, False, "S6a fleet curve at hub height (reading only)")
    pred_dev = np.abs(m0.predict({"sigma": m0.fixed}, full) - a.predict(a.fit(None), full)).max()
    res0 = fo.on_cv(m0, sample, "check")
    rmse0 = res0["df"].rmse_gw.mean()
    info = {"max_dev_p1_all_grid": dev_all, "max_dev_p1_outside_cutout_cell": dev_off,
            "node_hours_within_0.02_of_cutout": n_near, "max_dev_national_vs_S6a_mw": pred_dev,
            "cv_rmse_sigma0_gw": rmse0}
    print("check sigma=1e-6:", {k: round(float(v), 6) for k, v in info.items()})
    if dev_off > 1e-3 or abs(rmse0 - float(S6D["check_s6a_rmse_gw"])) > 5e-4:
        raise SystemExit(f"S6d numeric check failed: {info} - stop, no evaluation")
    return info, a


def write(ref, cand, s6a, info):
    """cv/S6d_months.csv, _summary.csv, _params.csv (METHOD.md 9 and 12.7)."""
    months, prow = [], []
    for res, role in [(ref, "reference"), (cand, "candidate"), (s6a, "reading_S6a")]:
        d = res["df"].copy()
        d["config"] = role
        d.insert(2, "option", NAME)
        months.append(d)
        m = res["model"]
        for k, p in res["params"].items():
            prow.append({"technology": TECH, "config": role, "model": m.name,
                         "fold": "all" if k == "all" else f"without_{k}", **m.describe(p),
                         **{f"edge_{e}": v for e, v in m.edges(p).items()}})
    months = pd.concat(months, ignore_index=True)
    K, R, A = (months[months.config == c] for c in ["candidate", "reference", "reading_S6a"])
    rule = {"technology": TECH, **cvlib.rule_check(K, R, cand["edges"]),
            "note": "S6d checked directly against f_on (METHOD.md 12.5, 2.3 a-d); computation only, no decision"}
    lesart = cvlib.rule_check(K, A, {})
    lesart = {k: v for k, v in lesart.items() if not k.startswith("rule_") and k != "all_criteria_met"}
    summ = cvlib.summarise(months)
    summ.insert(2, "model", [ref["model"].name, cand["model"].name, s6a["model"].name])
    summ = summ.merge(pd.DataFrame([{**rule, "config": "candidate"}]), on=["technology", "config"], how="left")
    for metric in ["mae_gw", "abs_bias_gw", "rmse_windy_gw", "duration_gw", "corr"]:
        pr = cvlib.paired(K, R, metric)
        summ.loc[summ.config == "candidate", f"d_{metric}"] = pr["d_mean"]
        summ.loc[summ.config == "candidate", f"se_{metric}"] = pr["d_se"]
    extra = {"technology": TECH, "config": "S6d vs S6a (nur Lesart)", "model": "S6d minus S6a",
             **lesart, "note": "reading only, not decisive"}
    for metric in ["mae_gw", "abs_bias_gw", "rmse_windy_gw", "duration_gw", "corr"]:
        pr = cvlib.paired(K, A, metric)
        extra[f"d_{metric}"], extra[f"se_{metric}"] = pr["d_mean"], pr["d_se"]
    summ = pd.concat([summ, pd.DataFrame([extra])], ignore_index=True)
    for k, v in info.items():
        summ.loc[summ.config == "candidate", f"check_{k}"] = v
    months.to_csv(OUT / f"{NAME}_months.csv", index=False, float_format="%.5f")
    summ.to_csv(OUT / f"{NAME}_summary.csv", index=False, float_format="%.5f")
    params = pd.DataFrame(prow)
    params.loc[(params.config == "candidate"), "edge_rule_sigma"] = cand["edges"]["sigma"]
    params.to_csv(OUT / f"{NAME}_params.csv", index=False, float_format="%.5f")
    return rule, summ, months


def binned_data(sample, vhub, P, width=0.5):
    """National forecast / P_tot against the capacity-weighted mean v_hub, bin means (orientation only:
    a national aggregate, not a per-node curve)."""
    vbar = vhub @ (P / P.sum())
    cf = sample.y(TECH) / P.sum()
    b = np.floor(vbar / width) * width + width / 2
    df = pd.DataFrame({"v": b, "cf": cf}).groupby("v").cf.agg(["mean", "size"])
    return vbar, cf, df[df["size"] >= 10]


def plot(months, sigma_all, model, sample, vhub, P, rule):
    fig, axes = plt.subplots(1, 2, figsize=(8.2, 3.6))
    ax = axes[0]
    styles = [("reference", "f_on (curve, current)", st.NEUTRAL, 1.6), ("reading_S6a", "S6a single turbine", st.ORANGE, 1.2),
              ("candidate", f"S6d fleet curve", st.SKY, 1.8)]
    ends = []
    for cfg, lab, c, lw in styles:
        d = months[months.config == cfg].sort_values("month")
        x = np.arange(len(d))
        ax.plot(x, d.rmse_gw, color=c, lw=lw, marker="o", ms=3, mew=0, zorder=3 if cfg == "candidate" else 2)
        ends.append([d.rmse_gw.iloc[-1], f"{lab}: {d.rmse_gw.mean():.2f}"])
    ax.set_ylim(bottom=0)
    span = ax.get_ylim()[1]
    ends.sort(key=lambda e: e[0])
    ypos = []
    for e in ends:
        yv = e[0] if not ypos else max(e[0], ypos[-1] + 0.07 * span)
        ypos.append(yv)
        ax.annotate(e[1], (x[-1], e[0]), xytext=(x[-1] + 0.3, yv), textcoords="data", va="center", fontsize=6.5,
                    color=st.TEXT)
    ax.set_xticks(x, [pd.Timestamp(2025, mo, 1).strftime("%b") for mo in d.month], fontsize=7)
    ax.set_xlim(-0.5, len(x) + 4.2)
    ax.set_title("Hourly RMSE per held-out month, GW", loc="left", fontsize=9)
    ax.annotate(f"S6d vs f_on: paired difference {rule['d_mean_gw']:+.3f} GW, SE {rule['d_se_gw']:.3f}",
                (0.01, 0.03), xycoords="axes fraction", fontsize=6.5, color=st.TEXT)

    ax = axes[1]
    vbar, cf, bins = binned_data(sample, vhub, P)
    ax.scatter(vbar, cf, s=1.5, color=st.FAINT, alpha=0.25, lw=0, zorder=1, rasterized=True)
    ax.plot(bins.index, bins["mean"], color=st.TEXT, lw=0, marker="o", ms=3, mew=0, zorder=4)
    v = np.linspace(0, 30, 3001)
    ax.plot(v, model.p1(v), color=st.ORANGE, lw=1.2, zorder=2)
    ax.plot(v, model.fleet(v, sigma_all), color=st.SKY, lw=1.8, zorder=3)
    ax.annotate("p_1 single turbine (S6a)", (13.5, 1.0), xytext=(14.5, 1.04), fontsize=6.5, color=st.TEXT)
    ax.annotate(f"P_fleet, sigma = {sigma_all:.3f}", (16, float(model.fleet(16.0, sigma_all))),
                xytext=(17.5, 0.90), fontsize=6.5, color=st.TEXT)
    ax.annotate("forecast / 65.9 GW vs weighted mean v_hub\n(dots: bin means, national, orientation only)",
                (0.98, 0.03), xycoords="axes fraction", ha="right", fontsize=6.2, color=st.TEXT)
    ax.set_xlim(0, 30)
    ax.set_ylim(0, 1.1)
    ax.set_xticks(range(0, 31, 5), [f"{t} m/s" if t == 30 else str(t) for t in range(0, 31, 5)], fontsize=7)
    ax.set_title("Onshore power curve, per unit of p_nom, vs hub-height wind", loc="left", fontsize=9)
    fig.suptitle("Onshore wind in Germany 2025: smoothed fleet curve S6d vs curve f_on and S6a",
                 x=0.01, ha="left", fontweight="bold", fontsize=10)
    fig.supxlabel("Leave-one-month-out vs the TSO day-ahead forecast, 11 months, no September; number after label = mean "
                  "over months. Right: sigma of the full-sample fit; steps above 12 m/s = 41-node quadrature of the "
                  "25 m/s cut-out.",
                  x=0.01, ha="left", fontsize=7, color=st.FAINT)
    fig.savefig(OUT / f"{NAME}.png", dpi=300)
    fig.savefig(OUT / f"{NAME}.pdf")
    plt.close(fig)


def main(plot_only=False):
    if not S6D.get("enabled", False):
        raise SystemExit("on_S6d.enabled is false - nothing computed")
    OUT.mkdir(exist_ok=True)
    st.use()
    sample = cvlib.load_sample()
    assert not (sample.sns.month == 9).any()
    vhub, P, extra = fo.on_inputs(sample)
    print(f"onshore buses {len(P)}, P_tot {P.sum():.0f} MW, v_r,on {fo.on_fleet_vr()[0]:.3f} m/s")
    if plot_only:
        months = pd.read_csv(OUT / f"{NAME}_months.csv")
        summ = pd.read_csv(OUT / f"{NAME}_summary.csv")
        prm = pd.read_csv(OUT / f"{NAME}_params.csv")
        sig = prm[(prm.config == "candidate") & (prm.fold == "all")].sigma.item()
        plot(months, sig, S6dModel(sample, vhub, P), sample, vhub, P, summ[summ.config == "candidate"].iloc[0])
        return
    info, m_a = checks(sample, vhub, P)
    ref = fo.on_cv(fit_ws.CurveModel(sample, TECH, False, fit_ws.SET["curve"], name="f_on, one curve on p_max_pu"),
                   sample, "reference")
    r_ref = ref["df"].rmse_gw.mean()
    print(f"reference f_on CV RMSE {r_ref:.4f} GW")
    if abs(r_ref - float(S6D["check_ref_rmse_gw"])) > 1e-3:
        raise SystemExit(f"reference f_on {r_ref:.4f} differs from {S6D['check_ref_rmse_gw']} by > 0.001 GW - stop")
    s6a = fo.on_cv(m_a, sample, "reading_S6a")
    model = S6dModel(sample, vhub, P)
    cand = fo.on_cv(model, sample, "candidate")
    rule, summ, months = write(ref, cand, s6a, info)
    sig = cand["params"]["all"]["sigma"]
    plot(months, sig, model, sample, vhub, P, rule)

    pd.set_option("display.width", 250)
    wide = months.pivot_table(index="month", columns="config", values=["rmse_gw", "bias_gw", "rmse_windy_gw"])
    print(wide.round(4).to_string())
    print(summ[["config", "rmse_gw", "mae_gw", "abs_bias_gw", "rmse_windy_gw", "duration_gw", "corr",
                "rmse_aug_gw", "rmse_oct_gw", "rmse_aug_oct_gw", "d_mean_gw", "d_se_gw", "windy_ratio",
                "rule_a", "rule_b", "rule_c", "rule_d", "params_at_edge", "all_criteria_met"]].to_string(index=False))
    print({k: round(v["sigma"], 4) for k, v in cand["params"].items()}, "edge rule:", cand["edges"])


if __name__ == "__main__":
    main(plot_only="--plot-only" in sys.argv)
