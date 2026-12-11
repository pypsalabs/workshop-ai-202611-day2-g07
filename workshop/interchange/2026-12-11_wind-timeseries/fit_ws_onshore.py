"""M2c onshore chain S6a -> S6b -> S6c (= S1a-S1c onshore), METHOD.md 2.4 and 6 "S6".

Run from the repo root (fit and CV only, no solve; writes only into cv/ of this folder):
    pixi run python workshop/interchange/2026-12-11_wind-timeseries/fit_ws_onshore.py

Separate from fit_ws.py (offshore chain runs there in parallel); imports cvlib and the reference CurveModel
from fit_ws.py, so the reference f_on is computed with exactly the code of S0/REPRO. Settings:
ws_settings_onshore.yaml. All functions/classes for onshore carry the prefix on_ / On.

Chain rule (METHOD.md 2.4), applied as pure computation (cvlib.rule_check); the orchestrator decides:
  S6a reported against f_on only; S6b checked against S6a; S6c against the last kept step; the finished
  chain against f_on (file prefix S6chain). No September, no curtailment, no training-week scores.

Fleet curve (METHOD.md S1a): p_ref = atlite NREL 2020ATB 5.5 MW / 5.5, stretched on the speed axis to
v_r,fleet = v_r,ref (SP_fleet/SP_ref)^(1/3); hard cut-out 25 m/s. v_hub = wnd100m (h/100)^wnd_shear_exp.
S6b: v' = alpha v_hub. S6c: v_eff = v' (1 - d w(v')), w = 1 below v_r, linear to 0 at v_r + 3 m/s.
"""

import itertools
import sys
from pathlib import Path

import numpy as np
import pandas as pd
import yaml
from scipy.optimize import least_squares

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import cvlib  # noqa: E402
import fit_ws  # noqa: E402  (reference CurveModel, plot style already on path)
import matplotlib.pyplot as plt  # noqa: E402
import studystyle as st  # noqa: E402

ON_SET = yaml.safe_load(open(HERE / "ws_settings_onshore.yaml"))
OUT = HERE / "cv"
TECH = "onwind"


# ---------------------------------------------------------------------------------------------------------
def on_reference_curve():
    import atlite

    f = Path(atlite.__file__).parent / "resources/windturbine" / ON_SET["on_reference_turbine"]["file"]
    t = yaml.safe_load(open(f))
    V, P = np.asarray(t["V"], float), np.asarray(t["POW"], float) / ON_SET["on_reference_turbine"]["p_rated_mw"]
    return V, P, str(f)


def on_fleet_vr():
    r = ON_SET["on_reference_turbine"]
    sp_ref = r["p_rated_mw"] * 1e6 / (np.pi * (r["rotor_m"] / 2) ** 2)
    sp = ON_SET["on_fleet"]["specific_power_w_m2"]
    return r["v_rated_ref"] * (sp / sp_ref) ** (1 / 3), sp_ref


class OnChainModel:
    """Physical onshore chain on D1 node wind. Parameters alpha (S6b) and d (S6c), fitted with
    least_squares(trf), bounds = ranges of METHOD.md, start = mid of range (alpha: value of the previous step
    in the same fold if given) plus the best point of a 9 (x 9) grid."""

    def __init__(self, sample, vhub, P, fit_alpha, fit_d, name, prev=None):
        self.y, self.vhub, self.P = sample.y(TECH), vhub, P
        self.V, self.Pn, _ = on_reference_curve()
        self.vr_ref = ON_SET["on_reference_turbine"]["v_rated_ref"]
        self.cut = ON_SET["on_reference_turbine"]["cut_out"]
        self.vr, _ = on_fleet_vr()
        self.fade = ON_SET["on_options"]["wake_fade_ms"]
        rg = ON_SET["on_options"]["ranges"]
        self.free = [p for p, f in [("alpha", fit_alpha), ("d", fit_d)] if f]
        self.bounds = {p: tuple(rg[p]) for p in self.free}
        self.prev, self.name = prev, name

    def on_cf(self, v):
        x = np.minimum(v * (self.vr_ref / self.vr), self.vr_ref)
        p = np.interp(x, self.V, self.Pn, left=0.0, right=0.0)
        p[v >= self.cut] = 0.0
        return p

    def on_national(self, theta, rows):
        a, d = theta.get("alpha", 1.0), theta.get("d", 0.0)
        v = a * self.vhub[rows]
        if d:
            w = np.clip(1 - (v - self.vr) / self.fade, 0.0, 1.0)
            v = v * (1 - d * w)
        return self.on_cf(v) @ self.P

    def fit(self, train):
        if not self.free:
            return {"alpha": 1.0, "d": 0.0}
        y = self.y[train]
        lo = np.array([self.bounds[p][0] for p in self.free])
        hi = np.array([self.bounds[p][1] for p in self.free])

        def res(x):
            return (self.on_national(dict(zip(self.free, x)), train) - y) / 1e3

        grid = [np.linspace(l, h, ON_SET["on_options"]["grid_points"]) for l, h in zip(lo, hi)]
        best_g = min(itertools.product(*grid), key=lambda x: np.sum(res(np.array(x)) ** 2))
        x_mid = (lo + hi) / 2
        if self.prev is not None and "alpha" in self.free and "alpha" in self.prev.free:
            x_mid[self.free.index("alpha")] = self.prev.fit(train)["alpha"]
        eps = 1e-9 * (hi - lo)
        best = None
        for x0 in (x_mid, np.array(best_g)):
            r = least_squares(res, np.clip(x0, lo + eps, hi - eps), bounds=(lo, hi), method="trf")
            if best is None or r.cost < best.cost:
                best = r
        out = {"alpha": 1.0, "d": 0.0} | dict(zip(self.free, map(float, best.x)))
        out["sse_gw2"] = 2 * best.cost
        return out

    def predict(self, params, rows):
        return self.on_national(params, rows)

    def edges(self, params):
        return {p: cvlib.at_edge(params[p], *self.bounds[p]) for p in self.free}

    def describe(self, params):
        return {"alpha": params["alpha"], "d": params["d"], "v_r_fleet": self.vr,
                "hub_height_m": ON_SET["on_fleet"]["hub_height_m"],
                "specific_power_w_m2": ON_SET["on_fleet"]["specific_power_w_m2"],
                "fleet_source": ON_SET["on_fleet"]["source"], "sse_train_gw2": params.get("sse_gw2", np.nan)}


# ---------------------------------------------------------------------------------------------------------
def on_inputs(sample):
    """v_hub (hours x buses) and weights P_b in the same column order; stops if a bus is missing."""
    v100 = cvlib.load_weather(TECH, "wnd100m", sample.sns)
    shear = cvlib.load_weather(TECH, "wnd_shear_exp", sample.sns)
    assert list(v100.columns) == list(shear.columns)
    cap = sample.cap[TECH]
    cap = cap[cap > 0]
    cols = [f"{c}|{b}" for b, c in cap.index]
    missing = sorted(set(cols) - set(v100.columns))
    if missing:
        raise SystemExit(f"D1 has no onshore series for {missing} - stop")
    h = ON_SET["on_fleet"]["hub_height_m"]
    vhub = (v100[cols] * (h / 100.0) ** shear[cols]).values
    return vhub, cap.values.astype(float), len(set(v100.columns) - set(cols))


def on_cv(model, sample, role):
    df, params = cvlib.run_cv(model, sample, TECH, role)
    folds = [model.edges(params[m]) for m in cvlib.MONTHS]
    edges = cvlib.edge_rule(model.edges(params["all"]), folds)
    return {"model": model, "df": df, "params": params, "edges": edges, "role": role}


def on_write(name, ref, cand, note):
    """Files of METHOD.md 9 for one step: candidate vs reference, rule (a)-(d) as computation only."""
    months, prow = [], []
    for res, role in [(ref, "reference"), (cand, "candidate")]:
        d = res["df"].copy()
        d["config"] = role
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
    return rule, summ


def on_offset_check(model, sample):
    """METHOD.md 1: correlation with lag -1/0/+1 h for S6a, reported only."""
    yhat = pd.Series(model.predict(model.fit(None), np.ones(len(sample.sns), bool)), index=sample.sns)
    y = pd.Series(sample.y(TECH), index=sample.sns)
    rows = []
    for lag in (-1, 0, 1):
        s = yhat.shift(lag, freq="h").reindex(y.index)
        ok = s.notna()
        rows.append({"lag_h": lag, "meaning": "model(t-lag) vs forecast(t)", "corr": np.corrcoef(s[ok], y[ok])[0, 1],
                     "hours": int(ok.sum())})
    df = pd.DataFrame(rows)
    df.to_csv(OUT / "S6a_offset.csv", index=False, float_format="%.5f")
    return df


def on_plot(results, chain_steps, rules):
    """Monthly CV RMSE of f_on and each chain step; identical series share one label, labels nudged apart."""
    fig, axes = plt.subplots(1, 2, figsize=(7.6, 3.6))
    styles = {"f_on": (st.NEUTRAL, 1.6), "S6a": (st.ORANGE, 1.2), "S6b": (st.GREEN, 1.2), "S6c": (st.SKY, 1.8)}
    for ax, (met, lab) in zip(axes, [("rmse_gw", "Hourly RMSE"),
                                     ("rmse_windy_gw", "RMSE, windiest quarter of each month")]):
        ends = []
        for key, res in results.items():
            c, lw = styles[key]
            d = res["df"]
            x = np.arange(len(d))
            ax.plot(x, d[met], color=c, lw=lw, marker="o", ms=3, mew=0, zorder=3 if key == "S6c" else 2)
            lbl = "f_on (curve, current)" if key == "f_on" else key + ("" if key in chain_steps else " (not kept)")
            same = [e for e in ends if np.allclose(e[2], d[met].values)]
            if same:
                same[0][1] += "; " + lbl + ", identical"
            else:
                ends.append([d[met].iloc[-1], lbl, d[met].values, d[met].mean()])
        ends.sort(key=lambda e: e[0])
        span = ax.get_ylim()[1]
        ypos = []
        for e in ends:
            yv = e[0] if not ypos else max(e[0], ypos[-1] + 0.06 * span)
            ypos.append(yv)
            ax.annotate(f"{e[1]}: {e[3]:.2f}", (x[-1], e[0]), xytext=(x[-1] + 0.3, yv), textcoords="data",
                        va="center", fontsize=6.5, color=st.TEXT)
        ax.set_xticks(x, [pd.Timestamp(2025, mo, 1).strftime("%b") for mo in d.month], fontsize=7)
        ax.set_xlim(-0.5, len(x) + 3.5)
        ax.set_ylim(bottom=0)
        ax.set_title(lab, loc="left", fontsize=9)
    r = rules["S6chain"]
    axes[0].annotate(f"chain {'-'.join(chain_steps)} vs f_on: paired difference {r['d_mean_gw']:+.3f} GW, "
                     f"SE {r['d_se_gw']:.3f}", (0.01, 0.03), xycoords="axes fraction", fontsize=6.5, color=st.TEXT)
    fig.suptitle("Onshore wind in Germany 2025: weather chain S6a-S6c vs curve, held-out months, GW",
                 x=0.01, ha="left", fontweight="bold", fontsize=10)
    fig.supxlabel("Leave-one-month-out against the TSO day-ahead forecast; number after the label = mean over "
                  "11 months. S6c fitted d = 0, identical to S6a. September is not in the data.",
                  x=0.01, ha="left", fontsize=7, color=st.FAINT)
    fig.savefig(OUT / "S6.png", dpi=300)
    fig.savefig(OUT / "S6.pdf")
    plt.close(fig)


def on_plot_from_csv():
    """Redraw S6.png from the written CSVs (no refit)."""
    res = {}
    for k, f, role in [("f_on", "S6a", "reference"), ("S6a", "S6a", "candidate"), ("S6b", "S6b", "candidate"),
                       ("S6c", "S6c", "candidate")]:
        m = pd.read_csv(OUT / f"{f}_months.csv")
        res[k] = {"df": m[m.config == role].reset_index(drop=True)}
    s = pd.read_csv(OUT / "S6chain_summary.csv").iloc[1]
    kept = ["S6a"] + [k for k in ["S6b", "S6c"] if pd.read_csv(OUT / f"{k}_summary.csv").iloc[1].all_criteria_met]
    on_plot(res, kept, {"S6chain": s})


def main():
    OUT.mkdir(exist_ok=True)
    st.use()
    sample = cvlib.load_sample()
    vhub, P, extra = on_inputs(sample)
    print(f"onshore buses with p_nom: {len(P)}, D1 columns without p_nom: {extra}, P_tot {P.sum():.0f} MW, "
          f"v_r,fleet {on_fleet_vr()[0]:.3f} m/s, mean v_hub {np.average(vhub.mean(0), weights=P):.2f} m/s")
    o = ON_SET["on_options"]
    ref = on_cv(fit_ws.CurveModel(sample, TECH, False, fit_ws.SET["curve"], name="f_on, one curve on p_max_pu"),
                sample, "reference")
    res, rules, kept = {"f_on": ref}, {}, []

    m_a = OnChainModel(sample, vhub, P, o["S6a"]["fit_alpha"], o["S6a"]["fit_d"], "S6a fleet curve at hub height")
    res["S6a"] = on_cv(m_a, sample, "candidate")
    rules["S6a"], _ = on_write("S6a", ref, res["S6a"], "chain start: reported against f_on only, not checked (2.4.2)")
    off = on_offset_check(m_a, sample)
    kept.append("S6a")

    m_b = OnChainModel(sample, vhub, P, True, False, "S6b alpha_on x v_hub")
    res["S6b"] = on_cv(m_b, sample, "candidate")
    rules["S6b"], _ = on_write("S6b", res["S6a"], res["S6b"], "checked against S6a (2.4.1)")
    b_ok = rules["S6b"]["all_criteria_met"]
    if b_ok:
        kept.append("S6b")
    base = "S6b" if b_ok else "S6a"

    m_c = OnChainModel(sample, vhub, P, b_ok, True,
                       "S6c alpha_on, d_on wake deficit" if b_ok else "S6c d_on wake deficit (alpha = 1)",
                       prev=m_b if b_ok else None)
    res["S6c"] = on_cv(m_c, sample, "candidate")
    rules["S6c"], _ = on_write("S6c", res[base], res["S6c"], f"checked against last kept step {base} (2.4.1)")
    if rules["S6c"]["all_criteria_met"]:
        kept.append("S6c")

    last = kept[-1]
    chain = dict(res[last])
    rules["S6chain"], summ = on_write("S6chain", ref, chain, f"finished chain {'-'.join(kept)} against f_on (2.4.3)")
    on_plot(res, kept, rules)

    pd.set_option("display.width", 250)
    print(off.to_string(index=False))
    table = []
    for k in ["S6a", "S6b", "S6c", "S6chain"]:
        s = pd.read_csv(OUT / f"{k}_summary.csv")
        table.append(s.assign(step=k))
    print(pd.concat(table)[["step", "config", "model", "rmse_gw", "rmse_windy_gw", "rmse_aug_gw", "rmse_oct_gw",
                            "rmse_aug_oct_gw", "corr", "d_mean_gw", "d_se_gw", "windy_ratio", "rule_a", "rule_b",
                            "rule_c", "rule_d", "params_at_edge", "all_criteria_met"]].round(4).to_string(index=False))
    print("kept chain:", kept)
    for k in ["S6b", "S6c"]:
        p = pd.read_csv(OUT / f"{k}_params.csv")
        print(k, p[p.config == "candidate"][["fold", "alpha", "d", "sse_train_gw2"] +
                                            [c for c in p.columns if c.startswith("edge_")]].round(4).to_string(index=False))


if __name__ == "__main__":
    if "--plot-only" in sys.argv:
        st.use()
        on_plot_from_csv()
    else:
        main()
