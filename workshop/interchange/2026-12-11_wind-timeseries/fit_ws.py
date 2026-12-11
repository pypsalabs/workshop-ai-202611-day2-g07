"""M2c: wind availability from the weather time series, options S0-S8 behind switches (METHOD.md).

Run from the repo root (S0 about 1-2 minutes; fit and CV only, no solve, writes only into this folder):
    pixi run python workshop/interchange/2026-12-11_wind-timeseries/fit_ws.py --option S0
    pixi run python workshop/interchange/2026-12-11_wind-timeseries/fit_ws.py --option REPRO

Settings: ws_settings.yaml (this folder). Shared CV code: cvlib.py. Output per option:
cv/<option>_months.csv, cv/<option>_summary.csv, cv/<option>_params.csv, cv/<option>.png/.pdf.

Adding an option (later subagents): write a model class with fit/predict/edges (interface in cvlib.py),
add a builder `def opt_<NAME>(sample, cfg) -> list[(tech, role, model)]` with role in {"reference",
"candidate"} and register it in OPTIONS; settings go into ws_settings.yaml under options.<NAME>.
Every fitted parameter (also those of earlier accepted steps) is refitted in each fold (METHOD.md 2.1).
No September, no curtailment, no training-week scores anywhere.
"""

import argparse
import sys
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
import yaml
from scipy.optimize import lsq_linear

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
sys.path.insert(0, str(HERE.parents[2] / "workshop/plotstyle"))
import cvlib  # noqa: E402
import studystyle as st  # noqa: E402

SET = yaml.safe_load(open(HERE / "ws_settings.yaml"))
OUT = HERE / "cv"
LABEL = {"onwind": "Onshore wind", "offwind": "Offshore wind"}


# ---------------------------------------------------------------------------------------------------------
# Curve on p_max_pu (current state, M2.3): monotone piecewise linear, lsq_linear as fit_wind.solve
# ---------------------------------------------------------------------------------------------------------
def curve_basis(P, p_nom, knots):
    k = np.asarray(knots)
    out = np.empty((len(P), len(k) - 1))
    for i in range(0, len(P), 1000):
        out[i:i + 1000] = np.einsum("tgk,g->tk", np.clip((P[i:i + 1000, :, None] - k[:-1]) / np.diff(k), 0, 1),
                                    p_nom)
    return out


def smooth_penalty(knots, p_nom_total, hours, smooth):
    w = np.diff(knots)
    D = np.zeros((len(w) - 1, len(w)))
    for i in range(len(w) - 1):
        D[i, i], D[i, i + 1] = -1 / w[i], 1 / w[i + 1]
    return smooth * p_nom_total * np.sqrt(hours) * D


class CurveModel:
    """f_s(p_max_pu) per season s; national = sum_g p_nom_g f_s(p_max_pu_g,t). 0 bounded parameters except
    the sum of rises <= 1 (edge rule only for that sum, METHOD.md 5)."""

    def __init__(self, sample, tech, seasonal, curve_cfg, penalty_hours=None, name=None):
        self.tech, self.month, self.y = tech, sample.month, sample.y(tech)
        self.knots = curve_cfg["knots"][tech]
        self.smooth = curve_cfg["smooth"]
        self.seasons = dict(curve_cfg["seasons"]) if seasonal else {"all": list(range(1, 13))}
        self.penalty_hours = penalty_hours or curve_cfg["penalty_hours"]
        self.P_tot = sample.p_nom[tech].sum()
        self.A = curve_basis(sample.pmax[tech], sample.p_nom[tech], self.knots)
        self.name = name or ("curve, " + ("winter/summer step" if seasonal else "one curve"))

    def fit(self, train):
        params = {}
        for s, ms in self.seasons.items():
            rows = train & np.isin(self.month, ms)
            N = rows.sum() if self.penalty_hours == "season" else train.sum()
            R = smooth_penalty(self.knots, self.P_tot, N, self.smooth)
            rises = lsq_linear(np.vstack([self.A[rows], R]), np.concatenate([self.y[rows], np.zeros(len(R))]),
                               bounds=(0, 1)).x
            params[s] = {"rises": rises / max(1.0, rises.sum()), "sum_raw": rises.sum()}
        return params

    def predict(self, params, rows):
        out = np.empty(rows.sum())
        m = self.month[rows]
        for s, ms in self.seasons.items():
            sel = np.isin(m, ms)
            out[sel] = self.A[rows][sel] @ params[s]["rises"]
        return out

    def edges(self, params):
        return {f"sum_rises_{s}": cvlib.at_edge(p["sum_raw"], 0.0, 1.0) for s, p in params.items()}

    def describe(self, params):
        """Flat dict for the parameter table: curve values y at the knots."""
        d = {}
        for s, p in params.items():
            y = np.concatenate([[0.0], np.cumsum(p["rises"])])
            d |= {f"{s}_y@{k:g}": v for k, v in zip(self.knots, y)}
            d[f"{s}_sum_rises_raw"] = p["sum_raw"]
        return d


# ---------------------------------------------------------------------------------------------------------
# Option builders
# ---------------------------------------------------------------------------------------------------------
def opt_S0(sample, cfg):
    tech = cfg["technology"]
    return [(tech, "reference", CurveModel(sample, tech, cfg["reference"]["seasonal"], SET["curve"])),
            (tech, "candidate", CurveModel(sample, tech, cfg["candidate"]["seasonal"], SET["curve"]))]


OPTIONS = {"S0": opt_S0}


# ---------------------------------------------------------------------------------------------------------
def run_option(name, sample):
    cfg = SET["options"][name]
    months, prow, rules = [], [], []
    by_tech = {}
    for tech, role, model in OPTIONS[name](sample, cfg):
        df, params = cvlib.run_cv(model, sample, tech, role)
        df.insert(2, "option", name)
        months.append(df)
        folds = [model.edges(params[m]) for m in cvlib.MONTHS]
        edges = cvlib.edge_rule(model.edges(params["all"]), folds)
        for k, p in params.items():
            prow.append({"technology": tech, "config": role, "model": model.name,
                         "fold": "all" if k == "all" else f"without_{k}", **model.describe(p),
                         **{f"edge_{e}": v for e, v in model.edges(p).items()}})
        by_tech.setdefault(tech, {})[role] = (df, edges)
    for tech, d in by_tech.items():
        cand, edges = d["candidate"]
        ref, _ = d["reference"]
        rules.append({"technology": tech, **cvlib.rule_check(cand, ref, edges)})
    months = pd.concat(months, ignore_index=True)
    summ = cvlib.summarise(months)
    rules = pd.DataFrame(rules)
    summ = pd.concat([summ[summ.config != "candidate"],
                      summ[summ.config == "candidate"].merge(rules, on="technology", how="left")],
                     ignore_index=True)
    months.to_csv(OUT / f"{name}_months.csv", index=False, float_format="%.5f")
    summ.to_csv(OUT / f"{name}_summary.csv", index=False, float_format="%.5f")
    pd.DataFrame(prow).to_csv(OUT / f"{name}_params.csv", index=False, float_format="%.5f")
    return months, summ, rules


def plot_option(name, months, summ, rules, title):
    techs = list(dict.fromkeys(months.technology))
    fig, axes = plt.subplots(len(techs), 2, figsize=(7.2, 3.2 * len(techs)), squeeze=False)
    for i, tech in enumerate(techs):
        for j, (met, lab) in enumerate([("rmse_gw", "hourly RMSE"), ("rmse_windy_gw", "RMSE, windiest quarter")]):
            ax = axes[i, j]
            for role, c, lw in [("reference", st.NEUTRAL, 1.4), ("candidate", st.BLUE, 1.8)]:
                d = months[(months.technology == tech) & (months.config == role)]
                s = summ[(summ.technology == tech) & (summ.config == role)].iloc[0]
                ax.plot(np.arange(len(d)), d[met], color=c, lw=lw, marker="o", ms=3.5, mew=0,
                        label=f"{role}: {d.model.iloc[0]} (mean {s[met]:.3f})")
            ax.set_xticks(np.arange(len(d)), [pd.Timestamp(2025, mo, 1).strftime("%b") for mo in d.month],
                          fontsize=7)
            ax.set_ylim(bottom=0)
            ax.set_title(f"{LABEL[tech]}, {lab}", loc="left", fontsize=9)
            ax.legend(loc="lower left", frameon=False, fontsize=6.5)
        r = rules[rules.technology == tech].iloc[0]
        axes[i, 0].annotate(f"paired difference {r.d_mean_gw:+.3f} GW, SE {r.d_se_gw:.3f}", (0.99, 0.25),
                            xycoords="axes fraction", ha="right", va="bottom", fontsize=7, color=st.TEXT)
    fig.suptitle(title, x=0.01, ha="left", fontweight="bold", fontsize=10)
    fig.supxlabel("Leave-one-month-out against the TSO day-ahead forecast, each month held out once; "
                  "September is not in the data.", x=0.01, ha="left", fontsize=7, color=st.FAINT)
    fig.savefig(OUT / f"{name}.png", dpi=300)
    fig.savefig(OUT / f"{name}.pdf")
    plt.close(fig)


def repro(sample):
    """Control: reproduce M2.3 (cv_timeseries.py, 'used now') and show the effect of the METHOD.md definitions."""
    cfg = SET["options"]["REPRO"]
    rows = []
    for tech, seasonal in cfg["seasonal"].items():
        for ph, windy, label in [("train", "year", "as cv_timeseries.py"),
                                 ("season", "month", "METHOD.md definitions")]:
            m = CurveModel(sample, tech, seasonal, SET["curve"], penalty_hours=ph)
            df, _ = cvlib.run_cv(m, sample, tech, label, windy=windy)
            rows.append(df)
    months = pd.concat(rows, ignore_index=True)
    summ = cvlib.summarise(months)
    months.to_csv(OUT / "REPRO_months.csv", index=False, float_format="%.5f")
    summ.to_csv(OUT / "REPRO_summary.csv", index=False, float_format="%.5f")
    pd.set_option("display.width", 220)
    print(summ.round(4).to_string(index=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--option", required=True, choices=[*OPTIONS, "REPRO"])
    args = ap.parse_args()
    OUT.mkdir(exist_ok=True)
    st.use()
    sample = cvlib.load_sample()
    if args.option == "REPRO":
        repro(sample)
        sys.exit()
    months, summ, rules = run_option(args.option, sample)
    pd.set_option("display.width", 220)
    print(summ.round(4).T.to_string())
    titles = {"S0": "Offshore wind in Germany 2025: one curve vs winter/summer curves, held-out months, GW"}
    plot_option(args.option, months, summ, rules, titles.get(args.option, args.option))
