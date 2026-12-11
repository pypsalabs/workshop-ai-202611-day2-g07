"""M2c offshore chain S1a -> S1b(ii) -> S1c -> S1d -> S1e, then S2 (METHOD.md 2.4, 6).

Run from the repo root (fit and CV only, no solve; writes only into cv/ of this folder):
    pixi run python workshop/interchange/2026-12-11_wind-timeseries/fit_ws_offshore.py
    pixi run python workshop/interchange/2026-12-11_wind-timeseries/fit_ws_offshore.py --plot-only

Own file (onshore runs in fit_ws_onshore.py); imports cvlib and the reference CurveModel from fit_ws.py, so
f_off (one curve on p_max_pu, current state after S0) is computed with exactly the code of S0. Settings:
ws_settings_offshore.yaml. Functions/classes carry the prefix off_ / Off.

Chain rule (METHOD.md 2.4) as pure computation (cvlib.rule_check); the orchestrator decides:
  S1a reported against f_off only; S1b against S1a; S1c, S1d, S1e each against the last kept step (a step
  that fails is dropped, the next one builds on the last kept step); finished chain against f_off
  (prefix S1chain); S2 against the better reference (finished chain if it meets all criteria, else f_off).
Data: D1 files without September only (cvlib.load_weather asserts it). No curtailment, no training scores.

Fleet curve (S1a): p_ref = atlite NREL 2020ATB 5.5 MW / 5.5, stretched on the speed axis to
v_r,fleet = 10.0 (SP_fleet / 228.7)^(1/3); hard cut-out 25 m/s (S1d: linear ramp 25 -> 30 m/s).
v_hub = wnd100m (h/100)^wnd_shear_exp. S1b: v' = alpha v_hub. S1c: v_eff = v'(1 - d w(v')).
S1e: cf * eta_avail * eta_el (D2). S2: g(v_hub) monotone piecewise linear, lsq_linear.
"""

import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from scipy.optimize import least_squares, lsq_linear

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cvlib  # noqa: E402
import fit_ws  # noqa: E402  (reference CurveModel; plot style already on sys.path)
import matplotlib.pyplot as plt  # noqa: E402
import studystyle as st  # noqa: E402

OFF_SET = yaml.safe_load(open(HERE / "ws_settings_offshore.yaml"))
OUT = HERE / "cv"
TECH = "offwind"


# ---------------------------------------------------------------------------------------------------------
# Inputs
# ---------------------------------------------------------------------------------------------------------
def off_fleet():
    """Values from D2 (group offwind) named in ws_settings_offshore.yaml; stops if a needed value is missing."""
    d2 = cvlib.load_fleet()
    f = OFF_SET["fleet"]
    g = d2[d2.group == f["group"]].set_index("item")

    def val(item):
        r = g.loc[item]
        if r.status == "not_found" or pd.isna(r.value):
            return np.nan, r.status
        return float(r.value), r.status

    out = {k: val(f[k + "_item"]) for k in ["hub_height", "specific_power", "availability", "electrical", "wake"]}
    out["rated"] = {i: val(i) for i in f["rated_speed_items"]}
    for k in ["hub_height", "specific_power"]:
        if np.isnan(out[k][0]):
            raise SystemExit(f"D2 offshore {k} not_found: substitute rule W08 needed - stop and report")
    return out


FLEET = off_fleet()


def off_reference_curve():
    import atlite

    f = Path(atlite.__file__).parent / "resources/windturbine" / OFF_SET["reference_turbine"]["file"]
    t = yaml.safe_load(open(f))
    return np.asarray(t["V"], float), np.asarray(t["POW"], float) / OFF_SET["reference_turbine"]["rated_mw"]


def off_vr():
    r = OFF_SET["reference_turbine"]
    sp_ref = r["rated_mw"] * 1e6 / (np.pi * (r["rotor_diameter_m"] / 2) ** 2)
    return r["v_rated_ref"] * (FLEET["specific_power"][0] / sp_ref) ** (1 / 3), sp_ref


def off_inputs(sample):
    """v_hub (hours x (bus, carrier) with p_nom > 0) and weights P_(b,c) in the same order."""
    v100 = cvlib.load_weather(TECH, "wnd100m", sample.sns)
    shear = cvlib.load_weather(TECH, "wnd_shear_exp", sample.sns)
    assert list(v100.columns) == list(shear.columns)
    cap = sample.cap[TECH]
    cap = cap[cap > 0]
    cols = [f"{c}|{b}" for b, c in cap.index]
    missing = sorted(set(cols) - set(v100.columns))
    if missing:
        raise SystemExit(f"D1 has no offshore series for {missing} - stop")
    h = FLEET["hub_height"][0]
    vhub = (v100[cols] * (h / OFF_SET["reference_turbine"]["ref_height_m"]) ** shear[cols]).values
    return vhub, cap.values.astype(float), cols


# ---------------------------------------------------------------------------------------------------------
# Physical chain
# ---------------------------------------------------------------------------------------------------------
class OffChainModel:
    """Chain on D1 node wind. Switches: alpha (S1b), d (S1c) fitted; storm (S1d), losses (S1e) fixed.
    Fit: least_squares(trf), bounds = METHOD.md ranges; starts = mid of range, value of the previous kept
    step in the same fold (if any), best point of a 9 (x 9) grid; lowest cost wins."""

    def __init__(self, sample, vhub, P, alpha=False, d=False, storm=False, losses=False, name="", prev=None):
        self.y, self.vhub, self.P = sample.y(TECH), vhub, P
        self.V, self.Pn = off_reference_curve()
        rt = OFF_SET["reference_turbine"]
        self.vr_ref, self.cut = rt["v_rated_ref"], rt["cut_out"]
        self.vr, _ = off_vr()
        self.fade = OFF_SET["wake_fade_ms"]
        self.storm, self.losses = storm, losses
        self.ramp = OFF_SET["storm_ramp"]
        self.eta = FLEET["availability"][0] * FLEET["electrical"][0] if losses else 1.0
        if losses and np.isnan(self.eta):
            raise SystemExit("S1e: availability or electrical efficiency not_found in D2 -> ausgelassen (Daten)")
        self.free = [p for p, f in [("alpha", alpha), ("d", d)] if f]
        self.bounds = {p: tuple(OFF_SET["ranges"][p]) for p in self.free}
        self.name, self.prev, self._cache = name, prev, {}

    def cf_of_v(self, v):
        """Fleet curve on effective speed (stretched NREL shape, cut-out or storm ramp), before losses."""
        x = np.minimum(v * (self.vr_ref / self.vr), self.vr_ref)
        p = np.interp(x, self.V, self.Pn, left=0.0, right=0.0)
        if self.storm:
            a, b = self.ramp
            p = p * np.clip((b - v) / (b - a), 0.0, 1.0)
        else:
            p = np.where(v >= self.cut, 0.0, p)
        return p * self.eta

    def v_eff(self, vhub, theta):
        v = theta.get("alpha", 1.0) * vhub
        dd = theta.get("d", 0.0)
        if dd:
            w = np.clip(1 - (v - self.vr) / self.fade, 0.0, 1.0)
            v = v * (1 - dd * w)
        return v

    def national(self, theta, rows):
        return self.cf_of_v(self.v_eff(self.vhub[rows], theta)) @ self.P

    def fit(self, train):
        key = train.tobytes()
        if key in self._cache:
            return self._cache[key]
        if not self.free:
            out = {"alpha": 1.0, "d": 0.0, "sse_gw2": float(np.sum(((self.national({}, train)
                                                                       - self.y[train]) / 1e3) ** 2))}
            self._cache[key] = out
            return out
        y = self.y[train]
        lo = np.array([self.bounds[p][0] for p in self.free])
        hi = np.array([self.bounds[p][1] for p in self.free])

        def res(x):
            return (self.national(dict(zip(self.free, x)), train) - y) / 1e3

        grid = [np.linspace(l, h, OFF_SET["grid_points"]) for l, h in zip(lo, hi)]
        best_g = min(itertools.product(*grid), key=lambda x: np.sum(res(np.array(x)) ** 2))
        starts = [(lo + hi) / 2, np.array(best_g)]
        if self.prev is not None and self.prev.free:
            pp = self.prev.fit(train)
            x_prev = (lo + hi) / 2
            for i, p in enumerate(self.free):
                if p in self.prev.free:
                    x_prev[i] = pp[p]
            starts.append(x_prev)
        eps = 1e-9 * (hi - lo)
        best = None
        for x0 in starts:
            r = least_squares(res, np.clip(x0, lo + eps, hi - eps), bounds=(lo, hi), method="trf")
            if best is None or r.cost < best.cost:
                best = r
        out = {"alpha": 1.0, "d": 0.0} | dict(zip(self.free, map(float, best.x)))
        out["sse_gw2"] = 2 * best.cost
        self._cache[key] = out
        return out

    def predict(self, params, rows):
        return self.national(params, rows)

    def edges(self, params):
        return {p: cvlib.at_edge(params[p], *self.bounds[p]) for p in self.free}

    def describe(self, params):
        return {"alpha": params["alpha"], "d": params["d"], "storm_ramp": self.storm, "losses": self.losses,
                "eta_losses": self.eta, "v_r_fleet": self.vr, "hub_height_m": FLEET["hub_height"][0],
                "specific_power_w_m2": FLEET["specific_power"][0], "n_fitted": len(self.free),
                "sse_train_gw2": params.get("sse_gw2", np.nan)}

    def curve(self, params, v):
        """Effective fleet curve cf(v_hub) with the given parameters (for the figure)."""
        return self.cf_of_v(self.v_eff(v, params))


# ---------------------------------------------------------------------------------------------------------
# S2: free fleet curve g(v_hub)
# ---------------------------------------------------------------------------------------------------------
class OffFreeCurve:
    """g monotone piecewise linear on fixed knots, 8 rises >= 0, g(0) = 0, sum <= 1 (as fit_wind.solve:
    lsq_linear with bounds (0, 1), rescaled if the sum exceeds 1); above 25 m/s 0 or the S1d ramp."""

    def __init__(self, sample, vhub, P, storm, name):
        c = OFF_SET["S2"]
        self.y, self.knots, self.smooth, self.storm, self.name = sample.y(TECH), np.asarray(c["knots"], float), \
            c["smooth"], storm, name
        self.P_tot = P.sum()
        self.ramp = OFF_SET["storm_ramp"]
        self.A = np.stack([self.basis(vhub[:, j]) * P[j] for j in range(vhub.shape[1])]).sum(0)

    def outer(self, v):
        if self.storm:
            a, b = self.ramp
            return np.clip((b - v) / (b - a), 0.0, 1.0)
        return (v < self.knots[-1]).astype(float)

    def basis(self, v):
        k = self.knots
        return np.clip((v[:, None] - k[:-1]) / np.diff(k), 0, 1) * self.outer(v)[:, None]

    def fit(self, train):
        R = fit_ws.smooth_penalty(self.knots, self.P_tot, train.sum(), self.smooth)
        rises = lsq_linear(np.vstack([self.A[train], R]), np.concatenate([self.y[train], np.zeros(len(R))]),
                           bounds=(0, 1)).x
        return {"rises": rises / max(1.0, rises.sum()), "sum_raw": rises.sum()}

    def predict(self, params, rows):
        return self.A[rows] @ params["rises"]

    def edges(self, params):
        # METHOD.md 5: only the sum of rises (if it binds), not the single rises
        return {"sum_rises": cvlib.at_edge(params["sum_raw"], 0.0, 1.0)}

    def describe(self, params):
        g = np.concatenate([[0.0], np.cumsum(params["rises"])])
        return {**{f"g@{k:g}": v for k, v in zip(self.knots, g)}, "sum_rises_raw": params["sum_raw"],
                "storm_ramp": self.storm, "n_fitted": len(self.knots) - 1}

    def curve(self, params, v):
        return self.basis(v) @ params["rises"]


# ---------------------------------------------------------------------------------------------------------
# CV, files, rule computation
# ---------------------------------------------------------------------------------------------------------
def off_cv(model, sample):
    df, params = cvlib.run_cv(model, sample, TECH, "x")
    folds = [model.edges(params[m]) for m in cvlib.MONTHS]
    edges = cvlib.edge_rule(model.edges(params["all"]), folds)
    return {"model": model, "df": df, "params": params, "edges": edges}


def off_write(name, ref, cand, note):
    """Files of METHOD.md 9 for one comparison: candidate vs reference, rule (a)-(d) as computation only."""
    months, prow = [], []
    for res, role in [(ref, "reference"), (cand, "candidate")]:
        d = res["df"].copy()
        d["config"] = role
        d["model"] = res["model"].name
        d.insert(2, "option", name)
        months.append(d)
        m = res["model"]
        for k, p in res["params"].items():
            prow.append({"technology": TECH, "config": role, "model": m.name,
                         "fold": "all" if k == "all" else f"without_{k}", **m.describe(p),
                         **{f"edge_{e}": v for e, v in m.edges(p).items()}})
    months = pd.concat(months, ignore_index=True)
    rule = {"technology": TECH, **cvlib.rule_check(months[months.config == "candidate"],
                                                   months[months.config == "reference"], cand["edges"]),
            "note": note}
    summ = cvlib.summarise(months)
    summ = pd.concat([summ[summ.config != "candidate"],
                      summ[summ.config == "candidate"].merge(pd.DataFrame([rule]), on="technology", how="left")],
                     ignore_index=True)
    summ.insert(2, "model", [ref["model"].name, cand["model"].name])
    for metric in ["mae_gw", "abs_bias_gw", "rmse_windy_gw", "duration_gw", "corr"]:
        pr = cvlib.paired(months[months.config == "candidate"], months[months.config == "reference"], metric)
        summ.loc[summ.config == "candidate", f"d_{metric}"] = pr["d_mean"]
        summ.loc[summ.config == "candidate", f"se_{metric}"] = pr["d_se"]
    months.to_csv(OUT / f"{name}_months.csv", index=False, float_format="%.5f")
    summ.to_csv(OUT / f"{name}_summary.csv", index=False, float_format="%.5f")
    pd.DataFrame(prow).to_csv(OUT / f"{name}_params.csv", index=False, float_format="%.5f")
    return rule


def off_offset_check(res, sample):
    """METHOD.md 1: correlation with lag -1/0/+1 h for S1a (full sample), reported only."""
    m = res["model"]
    yhat = pd.Series(m.predict(m.fit(np.ones(len(sample.sns), bool)), np.ones(len(sample.sns), bool)),
                     index=sample.sns)
    y = pd.Series(sample.y(TECH), index=sample.sns)
    rows = []
    for lag in (-1, 0, 1):
        s = yhat.shift(lag, freq="h").reindex(y.index)
        ok = s.notna()
        rows.append({"lag_h": lag, "meaning": "model(t-lag) vs forecast(t)",
                     "corr": np.corrcoef(s[ok], y[ok])[0, 1], "hours": int(ok.sum())})
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "S1a_offset.csv", index=False, float_format="%.5f")
    return df


# ---------------------------------------------------------------------------------------------------------
# Figures
# ---------------------------------------------------------------------------------------------------------
STYLES = {"f_off": (st.NEUTRAL, 1.8), "S1a": (st.ORANGE, 1.1), "S1b": (st.GREEN, 1.1), "S1c": (st.SKY, 1.1),
          "S1d": (st.PINK, 1.1), "S1e": (st.NAVY, 1.8),
          "S2": (st.BLUE, 1.8)}


def off_plot_months(series, kept, chain_rule, s2_rule, s2_ref):
    """Monthly CV RMSE of f_off, each chain step and S2; identical series share a label."""
    fig, axes = plt.subplots(1, 2, figsize=(8.4, 3.8))
    for ax, (met, lab) in zip(axes, [("rmse_gw", "Hourly RMSE"),
                                     ("rmse_windy_gw", "RMSE, windiest quarter of each month")]):
        ends = []
        for key, d in series.items():
            c, lw = STYLES[key]
            x = np.arange(len(d))
            ax.plot(x, d[met].values, color=c, lw=lw, marker="o", ms=2.8, mew=0, zorder=3 if lw > 1.5 else 2)
            lbl = ("f_off (one curve, current)" if key == "f_off" else
                   key + ("" if key in kept or key in ("S2",) else " (not kept)"))
            same = [e for e in ends if np.allclose(e[2], d[met].values)]
            if same:
                same[0][1] += f" = {lbl}"
            else:
                ends.append([d[met].iloc[-1], lbl, d[met].values, d[met].mean()])
        ax.set_ylim(bottom=0)
        ends.sort(key=lambda e: e[0])
        span = ax.get_ylim()[1]
        ypos = []
        for e in ends:
            yv = e[0] if not ypos else max(e[0], ypos[-1] + 0.055 * span)
            ypos.append(yv)
            ax.annotate(f"{e[1]}: {e[3]:.2f}", (x[-1], e[0]), xytext=(x[-1] + 0.35, yv), textcoords="data",
                        va="center", fontsize=6.2, color=st.TEXT)
        ax.set_xticks(x, [pd.Timestamp(2025, mo, 1).strftime("%b") for mo in d.month], fontsize=7)
        ax.set_xlim(-0.5, len(x) + 4.5)
        ax.set_title(lab, loc="left", fontsize=9)
    axes[0].annotate(f"chain {'-'.join(kept)} vs f_off: paired difference {chain_rule['d_mean_gw']:+.3f} GW, "
                     f"SE {chain_rule['d_se_gw']:.3f}\nS2 vs {s2_ref}: {s2_rule['d_mean_gw']:+.3f} GW, "
                     f"SE {s2_rule['d_se_gw']:.3f}", (0.01, 0.03), xycoords="axes fraction", fontsize=6.3,
                     color=st.TEXT)
    fig.suptitle("Offshore wind in Germany 2025: weather chain S1a-S1e and free curve S2 vs current curve, "
                 "held-out months, GW", x=0.01, ha="left", fontweight="bold", fontsize=9.5)
    fig.supxlabel("Leave-one-month-out against the TSO day-ahead forecast; number after the label = mean over "
                  "11 months. September is not in the data.", x=0.01, ha="left", fontsize=7, color=st.FAINT)
    fig.savefig(OUT / "S1.png", dpi=300)
    fig.savefig(OUT / "S1.pdf")
    plt.close(fig)


def off_plot_curves(sample, vhub, P, curves):
    """Fleet power curves (full-sample fits) on v_hub with the data: national forecast / P_tot against the
    capacity-weighted mean v_hub (hourly points and 0.5 m/s bin means). The data panel mixes buses, so it
    is a guide, not the per-bus fit target."""
    y = sample.y(TECH) / P.sum()
    vm = vhub @ P / P.sum()
    fig, ax = plt.subplots(figsize=(6.4, 3.8))
    ax.scatter(vm, y, s=1.5, color=st.NEUTRAL, alpha=0.35, lw=0, rasterized=True, zorder=1)
    bins = np.arange(0, 30.5, 0.5)
    idx = np.digitize(vm, bins)
    bm = pd.DataFrame({"v": vm, "y": y, "b": idx}).groupby("b").agg(v=("v", "mean"), y=("y", "mean"),
                                                                    n=("y", "size"))
    bm = bm[bm.n >= 10]
    ax.plot(bm.v, bm.y, color=st.TEXT, lw=0, marker="o", ms=3, zorder=4)
    v = np.linspace(0, 32, 641)
    for lbl, (fn, c, lw) in curves.items():
        cv = fn(v)
        ax.plot(v, cv, color=c, lw=lw, zorder=3)
        i = np.searchsorted(v, 19.0)
        ax.annotate(lbl, (v[i], cv[i]), xytext=(0, 4), textcoords="offset points", fontsize=7, color=st.TEXT,
                    va="bottom", ha="center")
    fig.supxlabel("Grey: TSO forecast / 9.5 GW per hour; black: mean per 0.5 m/s bin; x = capacity-weighted\n"
                  "mean v_hub (national, a guide only; the curves act per node). September not in the data.",
                  x=0.01, ha="left", fontsize=6.5, color=st.FAINT)
    ax.set_xlim(0, 32)
    ax.set_ylim(0, 1.08)
    ax.set_xlabel("wind speed at hub height (96 m), m/s")
    ax.set_title("Offshore fleet power curves in Germany 2025, fit on 11 months, p.u.", loc="left",
                 fontweight="bold", fontsize=9.5)
    fig.savefig(OUT / "S1_curves.png", dpi=300)
    fig.savefig(OUT / "S1_curves.pdf")
    plt.close(fig)


# ---------------------------------------------------------------------------------------------------------
def main(plot_only=False):
    OUT.mkdir(exist_ok=True)
    st.use()
    sample = cvlib.load_sample()
    vhub, P, cols = off_inputs(sample)
    vr, sp_ref = off_vr()
    print(f"offshore (bus, carrier) with p_nom: {len(P)} {cols}, P_tot {P.sum():.0f} MW; h {FLEET['hub_height']}, "
          f"SP {FLEET['specific_power']}, SP_ref {sp_ref:.2f}, v_r,fleet {vr:.3f} m/s; rated in D2 {FLEET['rated']}; "
          f"eta avail {FLEET['availability']}, el {FLEET['electrical']}, wake (report) {FLEET['wake']}; "
          f"mean v_hub (cap-weighted) {np.average(vhub.mean(0), weights=P):.2f} m/s")

    ref = off_cv(fit_ws.CurveModel(sample, TECH, False, fit_ws.SET["curve"], name="f_off, one curve on p_max_pu"),
                 sample)
    res, rules, kept = {"f_off": ref}, {}, []

    # S1a: chain start, 0 parameters, reported against f_off only
    cfg = {"alpha": False, "d": False, "storm": False, "losses": False}
    m = OffChainModel(sample, vhub, P, **cfg, name="S1a fleet curve at 96 m")
    res["S1a"] = off_cv(m, sample)
    rules["S1a"] = off_write("S1a", ref, res["S1a"], "chain start: reported against f_off only (2.4.2)")
    off = off_offset_check(res["S1a"], sample)
    kept.append("S1a")
    models = {"S1a": m}

    def step(name, add, label):
        nonlocal cfg
        base = kept[-1]
        c = cfg | add
        mm = OffChainModel(sample, vhub, P, **c, name=label(c), prev=models[base])
        res[name] = off_cv(mm, sample)
        rules[name] = off_write(name, res[base], res[name], f"checked against last kept step {base} (2.4.1)")
        models[name] = mm
        if rules[name]["all_criteria_met"]:
            kept.append(name)
            cfg = c

    def lab(c):
        parts = [p for p, f in [("alpha", c["alpha"]), ("d", c["d"])] if f]
        sw = [s for s, f in [("storm ramp", c["storm"]), ("losses", c["losses"])] if f]
        return "chain: " + ", ".join(["fitted " + "+".join(parts) if parts else "no fitted parameter"] + sw)

    step("S1b", {"alpha": True}, lambda c: "S1b " + lab(c))
    step("S1c", {"d": True}, lambda c: "S1c " + lab(c))
    step("S1d", {"storm": True}, lambda c: "S1d " + lab(c))
    step("S1e", {"losses": True}, lambda c: "S1e " + lab(c))

    last = kept[-1]
    rules["S1chain"] = off_write("S1chain", ref, res[last],
                                 f"finished chain {'-'.join(kept)} against f_off (2.4.3)")
    chain_ok = rules["S1chain"]["all_criteria_met"]

    # S2: free curve on v_hub (no alpha), S1d ramp above 25 m/s if S1d kept
    storm_kept = "S1d" in kept
    m2 = OffFreeCurve(sample, vhub, P, storm_kept, "S2 free curve g(v_hub)" + (", storm ramp" if storm_kept else ""))
    res["S2"] = off_cv(m2, sample)
    s2_ref = f"chain {last}" if chain_ok else "f_off"
    rules["S2"] = off_write("S2", res[last] if chain_ok else ref, res["S2"],
                            f"checked against the better reference: {s2_ref} (2.4.4)")
    other = ref if chain_ok else res[last]
    rules["S2_info"] = off_write("S2info", other, res["S2"],
                                 "information only: S2 against the other reference "
                                 + ("f_off" if chain_ok else f"chain {last}"))

    series = {k: res[k]["df"] for k in ["f_off", "S1a", "S1b", "S1c", "S1d", "S1e", "S2"]}
    off_plot_months(series, kept, rules["S1chain"], rules["S2"], s2_ref)
    pall = {k: res[k]["params"]["all"] for k in res}
    curves = {"S1a": (lambda v: models["S1a"].curve(pall["S1a"], v), st.ORANGE, 1.2),
              f"chain {last}": (lambda v: models[last].curve(pall[last], v), st.NAVY, 1.8),
              "S2": (lambda v: m2.curve(pall["S2"], v), st.BLUE, 1.8)}
    if last == "S1a":
        curves.pop(f"chain {last}")
    off_plot_curves(sample, vhub, P, curves)

    pd.set_option("display.width", 250)
    print(off.to_string(index=False))
    tab = []
    for k in ["S1a", "S1b", "S1c", "S1d", "S1e", "S1chain", "S2", "S2info"]:
        tab.append(pd.read_csv(OUT / f"{k}_summary.csv").assign(step=k))
    print(pd.concat(tab)[["step", "config", "model", "rmse_gw", "rmse_windy_gw", "rmse_aug_gw", "rmse_oct_gw",
                          "rmse_aug_oct_gw", "corr", "d_mean_gw", "d_se_gw", "windy_ratio", "rule_a", "rule_b",
                          "rule_c", "rule_d", "params_at_edge", "all_criteria_met"]].round(4).to_string(index=False))
    print("kept chain:", kept, "| chain vs f_off all criteria:", chain_ok, "| S2 reference:", s2_ref)
    for k in ["S1b", "S1c", "S1d", "S1e", "S2"]:
        p = pd.read_csv(OUT / f"{k}_params.csv")
        p = p[p.config == "candidate"].drop(columns=["technology", "config", "model"])
        print(k)
        print(p.round(4).to_string(index=False))


if __name__ == "__main__":
    main()
