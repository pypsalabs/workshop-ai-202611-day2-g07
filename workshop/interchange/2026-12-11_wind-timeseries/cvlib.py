"""Shared cross-validation scaffold for M2c (options S0-S8), fixed by METHOD.md sections 2 and 4.

Used by fit_ws.py and by later option subagents. Run nothing here directly.

Contents
  load_sample()          network after relocate_offshore, sample hours (2025 without September, joined
                         with the forecast on exact UTC time stamps), forecast, per-technology generators,
                         p_nom, p_max_pu, capacity per (bus, carrier) = weights P_(b,c) of METHOD.md 4
  load_weather(...)      D1 node series from data_weather/<tech>_<var>.csv.gz as hours x "<carrier>|<bus>"
  metrics(yhat, y, ...)  METHOD.md 2.2 for one held-out month (MW in, GW out)
  run_cv(model, ...)     11 folds (leave one month out), all parameters fitted on the 10 training months
  summarise(...)         mean over months (|bias| mean of magnitudes), sd of monthly RMSE, Aug, Oct, Aug/Oct
  paired(...)            d_m = RMSE_K,m - RMSE_R,m, mean, SE = sd(ddof=1)/sqrt(11)
  at_edge(...)           edge test of METHOD.md 5 (closer than 1 % of the range width to a bound)
  rule_check(...)        criteria (a)-(d) of METHOD.md 2.3 as plain computation; no decision is taken here

A model is any object with
  name                    str
  fit(train) -> params    train: bool mask over sample hours; params: dict (scalars or arrays)
  predict(params, rows)   national MW for the hours in bool mask `rows`
  edges(params) -> dict   {parameter: True if at the edge of its range} (empty dict if none is bounded)
"""

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT))
sys.path.insert(0, str(ROOT / "workshop"))

NETWORK = ROOT / "resources/de-backcast-2025/networks/backcast_2025.nc"
FORECAST = ROOT / "workshop/interchange/2026-12-11_wind-calibration/forecast_wind_2025_without_september.csv"
WEATHER = HERE / "data_weather"
FLEET = HERE / "data_fleet/fleet_parameters.csv"
TECH = {"onwind": "Wind onshore", "offwind": "Wind offshore"}
MONTHS = [1, 2, 3, 4, 5, 6, 7, 8, 10, 11, 12]
EXPECTED_HOURS = 8040
METRICS = ["rmse_gw", "mae_gw", "abs_bias_gw", "rmse_windy_gw", "duration_gw", "corr"]


class Sample:
    """Everything the folds need; built once by load_sample()."""

    def __init__(self, n, sns, fc):
        self.n, self.sns, self.fc = n, sns, fc
        self.month = sns.month.values
        de = n.generators.bus.map(n.buses.country) == "DE"
        self.gen, self.p_nom, self.pmax, self.cap = {}, {}, {}, {}
        for tech in TECH:
            g = n.generators.index[de & n.generators.carrier.str.startswith(tech)]
            self.gen[tech] = g
            self.p_nom[tech] = n.generators.p_nom[g].values
            self.pmax[tech] = n.generators_t.p_max_pu.loc[sns, g].values
            gg = n.generators.loc[g]
            self.cap[tech] = gg.groupby([gg.bus, gg.carrier]).p_nom.sum()  # P_(b,c), MW

    def y(self, tech):
        """Target forecast in MW for all sample hours."""
        return self.fc[TECH[tech]].values


def load_sample():
    import pypsa
    from calibration import relocate_offshore

    n = pypsa.Network(str(NETWORK))
    relocate_offshore(n)
    fc = pd.read_csv(FORECAST, index_col=0, parse_dates=True)
    sns = n.snapshots[n.snapshots.isin(fc.index)]
    fc = fc.reindex(sns)
    if len(sns) != EXPECTED_HOURS or fc[list(TECH.values())].isna().any().any():
        raise SystemExit(f"sample has {len(sns)} hours or gaps; expected {EXPECTED_HOURS} without gap - stop")
    assert not (sns.month == 9).any(), "September must not be in the sample"
    assert sorted(set(sns.month)) == MONTHS
    return Sample(n, sns, fc)


def load_weather(tech, var, index=None):
    """D1 node series, columns "<carrier>|<bus>". tech in {onwind, offwind}. Reindexed to `index` if given
    (exact UTC time stamps; missing hours raise, nothing is filled)."""
    df = pd.read_csv(WEATHER / f"{tech}_{var}.csv.gz", index_col=0, parse_dates=True)
    assert not (df.index.month == 9).any()
    if index is not None:
        missing = index.difference(df.index)
        if len(missing):
            raise SystemExit(f"D1 {tech}_{var}: {len(missing)} sample hours missing - stop")
        df = df.reindex(index)
    if df.isna().any().any():
        raise SystemExit(f"D1 {tech}_{var}: NaN in the sample - stop")
    return df


def load_fleet():
    """D2 parameter table (schema group, item, quantity, value, low, high, unit, ..., status)."""
    return pd.read_csv(FLEET)


def metrics(yhat, y):
    """METHOD.md 2.2 for one month. yhat, y in MW; windy = y >= Q75 of y in the same month (linear)."""
    e = yhat - y
    windy = y >= np.quantile(y, 0.75, method="linear")
    return {"rmse_gw": np.sqrt(np.mean(e ** 2)) / 1e3,
            "mae_gw": np.mean(np.abs(e)) / 1e3,
            "bias_gw": e.mean() / 1e3,
            "abs_bias_gw": abs(e.mean()) / 1e3,
            "rmse_windy_gw": np.sqrt(np.mean(e[windy] ** 2)) / 1e3,
            "duration_gw": np.mean(np.abs(np.sort(yhat) - np.sort(y))) / 1e3,
            "corr": np.corrcoef(yhat, y)[0, 1],
            "hours": int(len(y)), "windy_hours": int(windy.sum())}


def run_cv(model, sample, tech, config, windy="month"):
    """Leave-one-month-out. Returns (rows per month, params per fold incl. 'all' = fit on all 11 months).
    windy="year" uses the annual Q75 of the forecast (definition of the old cv_timeseries.py, only for the
    reproduction check)."""
    y, month = sample.y(tech), sample.month
    q_year = np.quantile(y, 0.75)
    rows, params = [], {}
    for mo in MONTHS:
        test = month == mo
        p = model.fit(~test)
        params[mo] = p
        yhat = model.predict(p, test)
        r = metrics(yhat, y[test])
        if windy == "year":
            w = y[test] >= q_year
            e = yhat - y[test]
            r["rmse_windy_gw"] = np.sqrt(np.mean(e[w] ** 2)) / 1e3 if w.any() else np.nan
            r["windy_hours"] = int(w.sum())
        rows.append({"technology": tech, "config": config, "model": model.name, "month": mo, **r})
    params["all"] = model.fit(np.ones(len(y), bool))
    return pd.DataFrame(rows), params


def summarise(months):
    """Per technology x config: mean over months, sd of monthly RMSE, Aug, Oct and their mean."""
    out = []
    for (tech, cfg), d in months.groupby(["technology", "config"], sort=False):
        r = {"technology": tech, "config": cfg}
        r |= {m: d[m].mean() for m in METRICS}
        r["rmse_month_sd_gw"] = d.rmse_gw.std(ddof=1)
        for mo, nm in [(8, "aug"), (10, "oct")]:
            r[f"rmse_{nm}_gw"] = d.loc[d.month == mo, "rmse_gw"].item()
        r["rmse_aug_oct_gw"] = (r["rmse_aug_gw"] + r["rmse_oct_gw"]) / 2
        out.append(r)
    return pd.DataFrame(out)


def paired(cand, ref, metric="rmse_gw"):
    """d_m = cand - ref per month (same months), mean, SE = sd(ddof=1)/sqrt(n)."""
    a = cand.set_index("month")[metric]
    b = ref.set_index("month")[metric].reindex(a.index)
    d = (a - b).values
    return {"d_mean": d.mean(), "d_se": d.std(ddof=1) / np.sqrt(len(d)), "n_months": len(d)}


def at_edge(value, low, high, tol=0.01):
    """True if value is closer than tol x (high - low) to either bound."""
    w = (high - low) * tol
    return bool(value < low + w or value > high - w)


def edge_rule(edge_flags_all, edge_flags_folds):
    """METHOD.md 5: a parameter is at the edge if so in the full fit or in >= 6 of 11 folds.
    edge_flags_*: dicts {param: bool}; folds: list of such dicts. Returns {param: bool}."""
    out = {}
    for p, v in edge_flags_all.items():
        k = sum(f.get(p, False) for f in edge_flags_folds)
        out[p] = bool(v or k >= 6)
    return out


def rule_check(cand, ref, edges=None):
    """Criteria (a)-(d) of METHOD.md 2.3 for one technology, on unrounded values. cand, ref: per-month rows.
    edges: {param: at_edge after edge_rule}. Returns dict with numbers and rule_a ... rule_d (bool).
    This is computation only; the orchestrator decides."""
    pr = paired(cand, ref)
    sc, sr = summarise(cand).iloc[0], summarise(ref).iloc[0]
    edges = edges or {}
    r = {"d_mean_gw": pr["d_mean"], "d_se_gw": pr["d_se"],
         "windy_ratio": sc.rmse_windy_gw / sr.rmse_windy_gw,
         "aug_oct_cand_gw": sc.rmse_aug_oct_gw, "aug_oct_ref_gw": sr.rmse_aug_oct_gw,
         "params_at_edge": ";".join(p for p, v in edges.items() if v)}
    r["rule_a"] = bool(pr["d_mean"] < 0 and abs(pr["d_mean"]) > 2 * pr["d_se"])
    r["rule_b"] = bool(sc.rmse_windy_gw <= 1.02 * sr.rmse_windy_gw)
    r["rule_c"] = bool(sc.rmse_aug_oct_gw <= sr.rmse_aug_oct_gw)
    r["rule_d"] = not any(edges.values())
    r["all_criteria_met"] = r["rule_a"] and r["rule_b"] and r["rule_c"] and r["rule_d"]
    return r
