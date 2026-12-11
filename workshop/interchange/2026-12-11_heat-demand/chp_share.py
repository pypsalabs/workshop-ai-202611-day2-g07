# SPDX-FileCopyrightText: Contributors to PyPSA-Eur <https://github.com/pypsa/pypsa-eur>
# SPDX-License-Identifier: MIT
"""CHP share of net capacity per model carrier in Germany, 2025 fleet (D5 a).

Usage:
  pixi run python -I chp_share.py <Kraftwerksliste.xlsx> <powerplants.csv> <out_csv>

Source 1: BNetzA Kraftwerksliste (column Waermeauskopplung_KWK), individual units >= 10 MW only.
Fleet 2025 = Jahr_Inbetriebnahme <= 2025 and (Jahr_Stilllegung empty or >= 2025),
             reserves outside the market excluded (Netzreserve, Kapazitaetsreserve,
             besonderes netztechnisches Betriebsmittel).
  value = this fleet; low/high = only status 'InBetrieb' (Nov 2026) vs. fleet incl. reserves.
Fallback (comparison only): share Set == 'CHP' in powerplants.csv, Country DE.
No market data are read.
"""

import sys

import pandas as pd

RESERVES = {
    "Netzreserve aufgrund § 13b EnWG",
    "Kapazitätsreserve aufgrund von § 13e EnWG",
    "besonderes netztechnisches Betriebsmittel",
    "Netzreserve aufgrund von KVBG",
}
OCGT_TECH = {"GasturbinenohneAbhitzekessel", "Verbrennungsmotor"}


def carrier(row):
    e, t = row.Energietraeger, row.Technologie_Stromerzeugung
    if e == "Braunkohle":
        return "lignite"
    if e == "Steinkohle":
        return "coal"
    if e == "Erdgas":
        return "OCGT" if t in OCGT_TECH else "CCGT"
    if e == "Mineraloelprodukte":
        return "oil"
    if e == "Biomasse":
        return "biomass"
    return None


def shares(d):
    d = d.assign(chp=d.Waermeauskopplung_KWK.eq("Ja"))
    tot = d.groupby("carrier").Nettonennleistung_MW.sum()
    chp = d[d.chp].groupby("carrier").Nettonennleistung_MW.sum()
    return (chp.reindex(tot.index).fillna(0) / tot), tot


def main(kwl, ppl, out):
    d = pd.read_excel(kwl, "Gesamtkraftwerksliste", header=6)
    d = d[d.EinheitMastrNummer.notna()]  # individual units only
    d = d[d.Land.eq("Deutschland")]
    d["carrier"] = d.apply(carrier, axis=1)
    d = d[d.carrier.notna()]
    life = (d.Jahr_Inbetriebnahme.fillna(0) <= 2025) & (
        d.Jahr_Stilllegung.isna() | (d.Jahr_Stilllegung >= 2025)
    )
    base = d[life & ~d.Kraftwerksstatus.isin(RESERVES)]
    s_mid, cap = shares(base)
    s_op, _ = shares(d[d.Kraftwerksstatus.eq("InBetrieb")])
    s_res, _ = shares(d[life])

    p = pd.read_csv(ppl)
    p = p[p.Country.eq("DE")]
    m = {"Lignite": "lignite", "Hard Coal": "coal", "Oil": "oil", "Bioenergy": "biomass"}
    p["carrier"] = p.Fueltype.map(m)
    gas = p.Fueltype.eq("Natural Gas")
    p.loc[gas & p.Technology.eq("CCGT"), "carrier"] = "CCGT"
    p.loc[gas & p.Technology.eq("OCGT"), "carrier"] = "OCGT"
    p = p[p.carrier.notna() & ~p.Set.eq("Store")]
    ppm = p[p.Set.eq("CHP")].groupby("carrier").Capacity.sum() / p.groupby("carrier").Capacity.sum()

    rows = []
    for c in ["lignite", "coal", "CCGT", "OCGT", "oil", "biomass"]:
        lo, hi = sorted([s_op.get(c, float("nan")), s_res.get(c, float("nan")), s_mid[c]])[::2]
        rows.append(dict(carrier=c, chp_share_bnetza=round(s_mid[c], 3), low=round(lo, 3),
                         high=round(hi, 3), capacity_mw_bnetza=round(cap[c], 0),
                         chp_share_ppm_fallback=round(ppm.get(c, float("nan")), 3)))
    r = pd.DataFrame(rows)
    r.to_csv(out, index=False)
    print(r.to_string())


if __name__ == "__main__":
    main(*sys.argv[1:4])
