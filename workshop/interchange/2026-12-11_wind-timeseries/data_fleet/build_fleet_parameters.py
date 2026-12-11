"""D2-kurz: fleet and loss parameters for the wind chain S1a/S1c/S1e.

Usage: pixi run python -I build_fleet_parameters.py <raw_dir> <out_csv>
<raw_dir> holds pdftotext -layout outputs: offshore.txt (WindGuard offshore 2024),
onshore.txt (WindGuard onshore 2024), nrel.txt (NREL/TP-6A40-91900), uba.txt (UBA 2013).
Every sourced number is asserted to appear verbatim in the extracted text.
"""
import sys
from pathlib import Path

import pandas as pd

R = "2026-12-11"
WG_OFF = ("Deutsche WindGuard, Status des Offshore-Windenergieausbaus in Deutschland - Jahr 2024, "
          "p. {p}, {t}; local copy workshop/interchange/2026-12-11_wind-fit/raw/windguard_status_offshore_2024.pdf")
WG_ON = ("Deutsche WindGuard, Status des Windenergieausbaus an Land in Deutschland - Jahr 2024, p. {p}, {t}; "
         "https://www.windguard.de/files/cto_layout/img/unternehmen/veroeffentlichungen/2025/"
         "Status%20des%20Windenergieausbaus%20an%20Land_Jahr%202024.pdf")
NREL = ("Lopez et al. 2025, Renewable Energy Technical Potential and Supply Curves for the Contiguous US: 2024 "
        "Edition, NREL/TP-6A40-91900, Table 4 'Offshore Wind Loss Statistics' (min/max/median), p. 14 (PDF p. 27); "
        "https://docs.nlr.gov/docs/fy25osti/91900.pdf")
UBA = ("Umweltbundesamt 2013, Potenzial der Windenergie an Land, p. 30 (PDF p. 32): 'Abschlag von 3 % auf den "
       "Ertrag' for non-availability (maintenance, repairs); https://www.umweltbundesamt.de/system/files/medien/378/"
       "publikationen/potenzial_der_windenergie.pdf")
CP_NOTE = ("derived: v_r = (2*SP/(rho*Cp_r))^(1/3), rho = 1.225 kg/m3, Cp at rated 0.30-0.45 (ASSUMPTION, no source; "
           "value = midpoint of range); SP from row above")


def check(txt, *needles):
    for n in needles:
        assert n in txt, f"not found in source text: {n!r}"


def vr(sp, cp):
    return (2 * sp / (1.225 * cp)) ** (1 / 3)


def main(raw, out):
    raw = Path(raw)
    off, on, nrel, uba = \
        [(raw / f).read_text() for f in ("offshore.txt", "onshore.txt", "nrel.txt", "uba.txt")]
    check(off, "9.222 MW", "1.639 OWEA", "5.627 kW", "136 m", "96 m", "378 W/m²")
    check(on, "63.551 MW", "28.717 WEA", "644 WEA", "5.112 kW", "146 m", "143 m", "302 W/m²")
    check(nrel, "Electrical              3.5%", "Availability            1.5%             13.2%              5.6%",
          "Wake                  4.4%              22%               11.6%")
    check(uba, "Abschlag von 3 % auf den", "Abschlag in Höhe von 10 % auf den Ertrag")

    rows = []

    def add(group, item, quantity, value, low, high, unit, source, status):
        rows.append(dict(group=group, item=item, quantity=quantity, value=value, low=low, high=high, unit=unit,
                         season="2025", source=source, retrieved=R, status=status))

    t_off = "table 'Durchschnittliche Anlagenkonfiguration', column 'Kumuliert 31.12.2024'"
    add("offwind", "fleet_capacity", "installed capacity in operation 31.12.2024", 9222, None, None, "MW",
        WG_OFF.format(p=3, t="Status table: 9.222 MW, 1.639 OWEA"), "ok")
    add("offwind", "hub_height", "fleet mean hub height (per-turbine mean, not capacity-weighted)", 96, None, None, "m",
        WG_OFF.format(p=7, t=t_off), "ok")
    add("offwind", "rotor_diameter", "fleet mean rotor diameter (per-turbine mean)", 136, None, None, "m",
        WG_OFF.format(p=7, t=t_off), "ok")
    add("offwind", "turbine_rating", "fleet mean turbine rating incl. upgrades", 5.627, None, None, "MW",
        WG_OFF.format(p=7, t=t_off), "ok")
    add("offwind", "specific_power", "fleet mean specific power", 378, None, None, "W/m2",
        WG_OFF.format(p=7, t=t_off), "ok")
    add("offwind", "hub_height_capacity_weighted", "capacity-weighted fleet hub height", None, None, None, "m",
        "not in WindGuard report (only per-turbine mean); no second source allowed (D2-kurz)", "not_found")
    add("offwind", "rated_wind_speed", "fleet rated wind speed (sourced)", None, None, None, "m/s",
        "not in WindGuard offshore report", "not_found")
    lo, hi = vr(378, 0.45), vr(378, 0.30)
    add("offwind", "rated_wind_speed_generic", "rated wind speed of a generic curve with fleet specific power",
        round((lo + hi) / 2, 2), round(lo, 2), round(hi, 2), "m/s", CP_NOTE, "derived")

    t_on = "table 'Durchschnittliche Anlagenkonfiguration der neu installierten Anlagen', row Deutschland"
    add("onwind", "fleet_capacity", "installed capacity 31.12.2024", 63551, None, None, "MW",
        WG_ON.format(p=3, t="Kumulierter Bestand 63.551 MW, 28.717 WEA"), "ok")
    add("onwind", "turbine_rating", "fleet mean turbine rating (capacity / turbine count)", round(63551 / 28717, 3),
        None, None, "MW", WG_ON.format(p=3, t="63.551 MW / 28.717 WEA"), "derived")
    add("onwind", "hub_height", "fleet mean hub height", None, None, None, "m",
        "WindGuard onshore 2024 gives only new installations; fleet value would need MaStR (not allowed in D2-kurz)",
        "not_found")
    add("onwind", "specific_power", "fleet mean specific power", None, None, None, "W/m2",
        "WindGuard onshore 2024 gives only new installations; fleet value would need MaStR", "not_found")
    add("onwind", "rated_wind_speed", "fleet rated wind speed", None, None, None, "m/s",
        "not in WindGuard onshore report", "not_found")
    add("onwind", "hub_height_new_2024", "mean hub height of 644 turbines installed 2024 (upper bound for fleet)",
        143, None, None, "m", WG_ON.format(p=6, t=t_on), "ok")
    add("onwind", "rotor_diameter_new_2024", "mean rotor diameter of turbines installed 2024", 146, None, None, "m",
        WG_ON.format(p=6, t=t_on), "ok")
    add("onwind", "turbine_rating_new_2024", "mean rating of turbines installed 2024", 5.112, None, None, "MW",
        WG_ON.format(p=6, t=t_on), "ok")
    add("onwind", "specific_power_new_2024", "mean specific power of turbines installed 2024 (lower bound for fleet)",
        302, None, None, "W/m2", WG_ON.format(p=6, t=t_on), "ok")

    # losses as multiplicative factors (1 - loss); low/high from the published min/max
    add("offwind", "availability_factor", "1 - availability loss; value = midpoint of min-max over US sites (median 0.944)", 0.9265, 0.868,
        0.985, "p.u.", NREL, "range")
    add("offwind", "electrical_factor", "1 - electrical loss (AC/DC conversion and cables, fixed 3.5 %)", 0.965,
        None, None, "p.u.", NREL, "ok")
    add("offwind", "wake_factor", "1 - internal wake loss; value = midpoint of min-max over US sites (median 0.884); Park model, internal wakes only",
        0.868, 0.78, 0.956, "p.u.", NREL, "range")
    add("onwind", "availability_factor", "1 - non-availability (maintenance, repairs), yield deduction", 0.97,
        None, None, "p.u.", UBA, "ok")
    pd.DataFrame(rows).to_csv(out, index=False)
    print(pd.DataFrame(rows)[["group", "item", "value", "low", "high", "unit", "status"]].to_string())


if __name__ == "__main__":
    main(*sys.argv[1:3])
