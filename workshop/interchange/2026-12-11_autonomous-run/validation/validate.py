"""Validation of the day-ahead price on the four fixed validation weeks of the AUTO run
(method_B3_B6/METHOD.md, section 3). Curtailment and training weeks are never read here.

    validate.py daily --pred-root <dir> --obs-dir <dir> --label <name> --out <csv>
    validate.py compare --step B3 --order <csv_alt1> <csv_alt2> --simpler <label> --out <csv>

`daily` reads <pred-root>/<monday>/predictions.csv (price_model) and <obs-dir>/prices_<monday>.csv
(price_eur_mwh), both naive UTC, and writes the daily MAE per local (Europe/Berlin) day, 28 rows;
a weekly summary goes to <out> with suffix _weeks.csv.
"""

import argparse
import sys
from pathlib import Path

import numpy as np
import pandas as pd

# Group decision G1 (DECISIONS_GROUP.md): the October week is dropped; it would need the September
# fuel prices, which contain the test week. 3 weeks = 21 days.
MONDAYS = ["2025-03-10", "2025-05-12", "2025-08-18"]
N_DAYS = 7 * len(MONDAYS)
TEST_START, TEST_END = pd.Timestamp("2025-09-13"), pd.Timestamp("2025-09-22")  # incl. lead-in days


def guard(times: pd.Series) -> None:
    if ((times >= TEST_START) & (times < TEST_END)).any():
        sys.exit("refused: a timestamp lies in the test week 13-21 September 2025")


def daily(a) -> None:
    rows, weeks = [], []
    for m in MONDAYS:
        p = pd.read_csv(Path(a.pred_root) / m / "predictions.csv", usecols=["time_utc", "price_model"])
        o = pd.read_csv(Path(a.obs_dir) / f"prices_{m}.csv", usecols=["time_utc", "price_eur_mwh"])
        for df in (p, o):
            df["time_utc"] = pd.to_datetime(df.time_utc)
            guard(df.time_utc)
        j = p.merge(o, on="time_utc", how="inner")
        j["day"] = j.time_utc.dt.tz_localize("UTC").dt.tz_convert("Europe/Berlin").dt.date.astype(str)
        start = pd.Timestamp(m)
        days = [str((start + pd.Timedelta(days=k)).date()) for k in range(7)]
        j = j[j.day.isin(days)]
        j["err"] = j.price_model - j.price_eur_mwh
        for d in days:
            s = j[j.day == d]
            if len(s) < 20:
                sys.exit(f"day {d} of week {m} has only {len(s)} hours")
            rows.append({"week": m, "day_local": d, "n_hours": len(s),
                         "mae_eur_mwh": s.err.abs().mean(), "bias_eur_mwh": s.err.mean()})
        weeks.append({"label": a.label, "week": m, "n_hours": len(j),
                      "mae_eur_mwh": j.err.abs().mean(), "bias_eur_mwh": j.err.mean(),
                      "model_mean": j.price_model.mean(), "observed_mean": j.price_eur_mwh.mean(),
                      "neg_hours_model": int((j.price_model < 0).sum()),
                      "neg_hours_observed": int((j.price_eur_mwh < 0).sum())})
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    d = pd.DataFrame(rows).assign(label=a.label)
    d.round(3).to_csv(out, index=False)
    w = pd.DataFrame(weeks)
    w.round(3).to_csv(out.with_name(out.stem + "_weeks.csv"), index=False)
    print(w.round(2).to_string(index=False))
    print(f"mean daily MAE over {len(d)} days: {d.mae_eur_mwh.mean():.2f} EUR/MWh")


def compare(a) -> None:
    alts = [pd.read_csv(f) for f in a.order]
    labels = [x.label.iloc[0] for x in alts]
    mae = pd.DataFrame({lab: x.set_index("day_local").mae_eur_mwh for lab, x in zip(labels, alts)})
    if len(mae.dropna()) != N_DAYS:
        sys.exit(f"rule not applicable: fewer than {N_DAYS} valid days")
    means = mae.mean()
    best = means.idxmin()
    res, accepted = [], None
    for lab in labels:
        d = mae[lab] - mae[best]
        se = d.std(ddof=1) / np.sqrt(len(d))
        qual = lab == best or d.mean() < 2 * se or d.abs().max() < 1e-6  # review B1: tie counts as qualified
        res.append({"label": lab, "mean_daily_mae": means[lab], "d_mean": d.mean(), "se": se,
                    "d_over_2se": d.mean() / (2 * se) if se > 0 else np.nan, "qualifiziert": qual})
        if qual and accepted is None:
            accepted = lab
    # tie: identical daily errors between the accepted and another qualified alternative
    grund = "erste qualifizierte Alternative in der Reihenfolge"
    for r in res:
        if r["qualifiziert"] and r["label"] != accepted:
            if (mae[r["label"]] - mae[accepted]).abs().max() < 1e-6 and a.simpler in (r["label"], accepted):
                accepted, grund = a.simpler, "Gleichstand (identische Tagesfehler): einfachere Alternative"
    for r in res:
        r["angenommen"] = r["label"] == accepted
        r["grund"] = grund if r["angenommen"] else ("nicht qualifiziert" if not r["qualifiziert"]
                                                    else "spätere Alternative in der Reihenfolge")
    out = pd.DataFrame(res).assign(step=a.step)
    out.round(3).to_csv(a.out, index=False)
    print(out.round(3).to_string(index=False))


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="mode", required=True)
    d = sub.add_parser("daily")
    d.add_argument("--pred-root", required=True)
    d.add_argument("--obs-dir", required=True)
    d.add_argument("--label", required=True)
    d.add_argument("--out", required=True)
    c = sub.add_parser("compare")
    c.add_argument("--step", required=True)
    c.add_argument("--order", nargs="+", required=True)
    c.add_argument("--simpler", required=True)
    c.add_argument("--out", required=True)
    a = ap.parse_args()
    daily(a) if a.mode == "daily" else compare(a)
