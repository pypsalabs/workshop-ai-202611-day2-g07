"""D7: marketing of German wind/solar -> res_marketing.csv (values transcribed from sources, see NOTES.md).

Test-week guard: monthly market values of September 2025 and the 2025 annual market values (which
contain September) are NOT used. Usage: pixi run python -I build_res_marketing.py <outdir>
"""
import sys
from pathlib import Path

import pandas as pd

out = Path(sys.argv[1])
RET = "2026-12-11"
EEGFB = ("UeNB 'Ermittlung des EEG-Finanzierungsbedarfs 2025' (25.10.2024), p.5 table 'Installierte Leistung "
         "Ende 2025 nach Veraeusserungsform' (forecast); https://www.netztransparenz.de/xspproxy/api/staticfiles/"
         "ntp-relaunch/dokumente/erneuerbare%20energien%20und%20umlagen/eeg/20241025%20ver%C3%B6ffentlichung%20"
         "eeg-finanzierungsbedarf%202025.pdf")
EEGFB_P7 = EEGFB.replace("p.5 table 'Installierte Leistung Ende 2025 nach Veraeusserungsform' (forecast)",
                         "p.7 table 'Spezifische Foerdersaetze', column 'Ø anzulegender Wert in der Marktpraemie'")
EEGFB_P8 = EEGFB.replace("p.5 table 'Installierte Leistung Ende 2025 nach Veraeusserungsform' (forecast)",
                         "p.6 (Stromerzeugung 2025, Marktpraemie MWh) and p.8 (Marktpraemie EUR) forecast")
SS = "Solarserver monthly articles 'Monatsmarktwert Solar' 2025 (UeNB values), URLs in NOTES.md"
NK = "Next Kraftwerke blog 'Strommarkt November 2025' (rounded); https://www.next-kraftwerke.de/energie-blog/strommarkt-november-2025"

# capacity end 2025 [MW]: fixed, fixed_expired, market premium, other DM
cap = {"onwind": (481, 0, 50605, 12580), "offwind": (0, 0, 7954, 1880), "solar": (64349, 912, 38705, 6873)}
aw = {"onwind": 85.18, "offwind": 170.26, "solar": 125.92}  # EUR/MWh
gen_mp = {"onwind": 85_664_068, "offwind": 23_411_726, "solar": 31_318_331}  # MWh
prem_eur = {"onwind": 477_799_560, "offwind": 1_900_426_868, "solar": 1_935_110_351}
# monthly market values 2025, ct/kWh; Aug not found, Sep EXCLUDED (test week), Dec not searched
mw = {  # month: (solar, onwind, offwind, source)
    "2025-01": (11.511, 8.506, 9.702, SS), "2025-02": (11.099, 11.591, 11.741, SS),
    "2025-03": (5.027, 7.513, 8.136, SS), "2025-04": (3.041, 7.314, 7.318, SS),
    "2025-05": (1.997, 6.171, 6.338, SS), "2025-06": (1.843, 5.141, 5.823, SS),
    "2025-07": (5.923, 8.171, 8.294, SS), "2025-10": (6.98, 5.579, 6.867, SS),
    "2025-11": (9.1, 8.93, 9.09, NK),
}
idx = {"solar": 0, "onwind": 1, "offwind": 2}
rows = []
def add(item, q, v, lo, hi, unit, src, st, season="year"):
    rows.append(dict(group="res_marketing", item=item, quantity=q, value=v, low=lo, high=hi, unit=unit,
                     season=season, source=src, retrieved=RET, status=st))

for t, (f, fe, mp, so) in cap.items():
    tot = f + fe + mp + so
    add(t, "capacity_total_end2025", tot, "", "", "MW", EEGFB, "ok")
    add(t, "share_fixed_tariff", round((f + fe) / tot, 4), "", "", "1", EEGFB, "derived")
    add(t, "share_market_premium", round(mp / tot, 4), "", "", "1", EEGFB, "derived")
    add(t, "share_other_direct_marketing", round(so / tot, 4), "", "", "1", EEGFB, "derived")
    add(t, "share_direct_marketing", round((mp + so) / tot, 4), "", "", "1", EEGFB, "derived")
    add(t, "mean_applicable_value_AW", aw[t], "", "", "EUR/MWh", EEGFB_P7, "ok")
    add(t, "mean_premium_forecast_2025", round(prem_eur[t] / gen_mp[t], 2), "", "", "EUR/MWh", EEGFB_P8, "derived")
    for m, v in mw.items():
        add(t, "market_value_month", round(v[idx[t]] * 10, 2), "", "", "EUR/MWh", v[3], "ok", season=m)
    vals = [v[idx[t]] * 10 for v in mw.values()]
    lo, hi = max(0.0, aw[t] - max(vals)), max(0.0, aw[t] - min(vals))
    add(t, "market_premium_2025", round((lo + hi) / 2, 2), round(lo, 2), round(hi, 2), "EUR/MWh",
        "AW (EEG-FB 2025 p.7) minus monthly market values 2025 Jan-Jul, Oct, Nov (no Aug, no Sep)", "range")
for m in ("2025-08", "2025-12"):
    for t in cap:
        add(t, "market_value_month", "", "", "", "EUR/MWh", "not searched/found within source limit", "not_found", season=m)

RD = ("BNetzA Festlegung Mindestfaktoren PGMF-8116-EnWG §13j (Nov 2020), reported by pv magazine 30.11.2020 "
      "https://www.pv-magazine.de/2020/11/30/bundesnetzagentur-redispatch-2-0-konkretisiert-mit-mindestfaktoren-den-einspeisevorrang-fuer-erneuerbare/")
add("redispatch", "min_factor_RES", 10, "", "", "1", RD, "ok")
add("redispatch", "min_factor_CHP", 5, "", "", "1", RD, "ok")
SM = ("SMARD/BNetzA 'Netzengpassmanagement 2024: Volumen und Kosten gesunken' (02.04.2025): conventional "
      "redispatch cost 1125 MEUR / 22777 GWh (2024), 1882 MEUR / 27068 GWh (2023); "
      "https://www.smard.de/page/home/topic-article/444/216636/volumen-und-kosten-gesunken")
c24, c23 = 1125e6 / 22777e3, 1882e6 / 27068e3
add("redispatch", "conv_redispatch_cost", round((c24 + c23) / 2, 1), round(c24, 1), round(c23, 1), "EUR/MWh", SM, "range")
add("redispatch", "C_REDISP", round(10 * (c24 + c23) / 2, 0), round(10 * c24, 0), round(10 * c23, 0), "EUR/MWh",
    "min_factor_RES x conv_redispatch_cost (rows above)", "derived")
SSG = ("Solarspitzengesetz (EEG change in force 25.02.2025), §51 EEG: AW = 0 in every quarter hour with negative "
       "day-ahead price for new plants >= 2 kW from 25.02.2025 (<100 kW only after smart meter); compensation by "
       "extending support period (§51a); §9: 60 % feed-in cap for new small plants without smart meter; "
       "summary co2online https://www.co2online.de/modernisieren-und-bauen/photovoltaik/solarspitzengesetz/")
add("solarspitzengesetz", "premium_at_negative_price_new_plants", 0, "", "", "EUR/MWh", SSG, "ok")
add("solarspitzengesetz", "feedin_cap_new_small_pv_without_smart_meter", 0.6, "", "", "1", SSG, "ok")
add("solarspitzengesetz", "rule_existing_plants_consecutive_negative_hours", "", "", "", "h",
    "§51 EEG 2023 duration rule for older plants not confirmed within source limit", "not_found")
df = pd.DataFrame(rows)
df.to_csv(out / "res_marketing.csv", index=False)
print(df[df.quantity.isin(["share_fixed_tariff", "share_market_premium", "share_direct_marketing",
                           "market_premium_2025", "mean_premium_forecast_2025", "conv_redispatch_cost", "C_REDISP"])]
      [["item", "quantity", "value", "low", "high", "unit", "status"]].to_string())
