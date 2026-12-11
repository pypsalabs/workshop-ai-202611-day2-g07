"""D3: monthly fuel and CO2 prices Dec 2024 - Dec 2025 in EUR/MWh_th (EUR/t for CO2).

Usage:
  pixi run python -I build_fuel_prices.py <worldbank_xlsx> <ecb_csv_1> <ecb_csv_2> <eex_auction_xlsx_2025> <out_csv> [<eex_auction_xlsx_2024>]

September 2025 is blocked: its row is written with status=excluded and no value; every
input row dated in September 2025 is dropped before any calculation.
"""
import sys

import pandas as pd

RETRIEVED = "2026-12-11"
MONTHS = pd.period_range("2024-12", "2025-12", freq="M")
BLOCK = pd.Period("2025-09", freq="M")

MWH_PER_MMBTU = 0.29307           # task definition; = 1/3.41214 as in scripts/build_monthly_prices.py
MWH_PER_T_COAL = 25.1 / 3.6       # 25.1 GJ/t (task definition) -> 6.9722 MWh/t
MWH_PER_BBL = 5.8 * MWH_PER_MMBTU  # 5.8 MMBtu/bbl (EIA convention) = 1.6998 MWh/bbl = 1/0.5883 as in build_monthly_prices.py

SRC_WB = ("World Bank Pink Sheet CMO-Historical-Data-Monthly.xlsx (Jan 2026 edition), sheet 'Monthly Prices', "
          "column '{col}'; local copy data/worldbank_commodity_prices/archive/jan-2026/, "
          "https://www.worldbank.org/en/research/commodity-markets")
SRC_ECB = ("ECB EXR M.USD.EUR.SP00.A monthly average, "
           "https://data-api.ecb.europa.eu/service/data/EXR/M.USD.EUR.SP00.A")
SRC_EEX = ("EEX Primary Market Auction Report 2025, column 'Auction Price EUR/tCO2', all successful auctions "
           "(CAP3 EU, DE, PL, NI), unweighted monthly mean; "
           "https://public.eex-group.com/eex/eua-auction-report/emission-spot-primary-market-auction-report-2025-data.xlsx "
           "(Dec 2024 from ...-2024-data.xlsx)")
SRC_LIG = ("Fraunhofer ISE, Stromgestehungskosten Erneuerbare Energien, Juli 2024, Tabelle 5 (Brennstoffpreise, "
           "Braunkohle 2024 = 2,3 EUR/MWh), PDF p. 19; https://www.ise.fraunhofer.de/content/dam/ise/de/documents/"
           "publications/studies/DE2024_ISE_Studie_Stromgestehungskosten_Erneuerbare_Energien.pdf")


def drop_sep(s):
    return s[s.index != BLOCK]


def main(wb, ecb1, ecb2, eex, out, eex_prev=None):
    df = pd.read_excel(wb, sheet_name="Monthly Prices", skiprows=[0, 1, 2, 3, 5], header=0,
                       index_col=0, na_values=["…"])
    df.index = pd.PeriodIndex([pd.Period(str(i).replace("M", "-"), freq="M") for i in df.index])
    df = df.loc[df.index.isin(MONTHS) & (df.index != BLOCK)]
    cols = {"gas": "Natural gas, Europe", "coal": "Coal, South African **",
            "coal_aus": "Coal, Australian", "oil": "Crude oil, Brent"}
    wbv = {k: drop_sep(df[c].astype(float)) for k, c in cols.items()}

    fx = pd.concat([pd.read_csv(f) for f in (ecb1, ecb2)])
    fx = pd.Series(fx["OBS_VALUE"].values, index=pd.PeriodIndex(fx["TIME_PERIOD"], freq="M"))
    fx = drop_sep(fx)  # USD per EUR

    au = pd.concat([pd.read_excel(f, header=5) for f in (eex, eex_prev) if f]).dropna(subset=["Date"])
    au = au[au["Status"].astype(str).str.lower().str.startswith("success")]
    au["m"] = pd.to_datetime(au["Date"]).dt.to_period("M")
    au = au[au["m"] != BLOCK]
    price_col = [c for c in au.columns if str(c).startswith("Auction Price")][0]
    eua = au.groupby("m")[price_col].agg(["mean", "min", "max", "count"])

    rows = []
    for m in MONTHS:
        ms = str(m)
        if m == BLOCK:
            for item, unit in [("gas", "EUR/MWh_th"), ("coal", "EUR/MWh_th"), ("oil", "EUR/MWh_th"),
                               ("co2", "EUR/t"), ("lignite", "EUR/MWh_th"), ("usd_per_eur", "USD/EUR")]:
                rows.append(dict(group="fuel" if item not in ("co2", "usd_per_eur") else ("co2" if item == "co2" else "fx"),
                                 item=item, quantity="monthly price", value=None, low=None, high=None, unit=unit,
                                 season=ms, source="September 2025 excluded (contains test week 15-21 Sep)",
                                 retrieved=RETRIEVED, status="excluded"))
            continue
        r = fx.get(m)
        rows.append(dict(group="fx", item="usd_per_eur", quantity="ECB reference rate monthly mean", value=round(r, 5),
                         low=None, high=None, unit="USD/EUR", season=ms, source=SRC_ECB, retrieved=RETRIEVED, status="ok"))
        g = wbv["gas"].get(m)
        rows.append(dict(group="fuel", item="gas", quantity="Natural gas Europe (TTF) monthly mean",
                         value=round(g / r / MWH_PER_MMBTU, 3), low=None, high=None, unit="EUR/MWh_th", season=ms,
                         source=SRC_WB.format(col="Natural gas, Europe ($/mmbtu)") + f"; {g:.3f} USD/MMBtu; FX: " + SRC_ECB
                         + "; 1 MMBtu = 0.29307 MWh", retrieved=RETRIEVED, status="derived"))
        c = wbv["coal"].get(m)
        col = "Coal, South African ($/mt)"
        if pd.isna(c):
            c = wbv["coal_aus"].get(m)
            col = "Coal, Australian ($/mt) [fallback]"
        rows.append(dict(group="fuel", item="coal", quantity="hard coal monthly mean",
                         value=round(c / r / MWH_PER_T_COAL, 3), low=None, high=None, unit="EUR/MWh_th", season=ms,
                         source=SRC_WB.format(col=col) + f"; {c:.2f} USD/t; FX: ECB; 25.1 GJ/t", retrieved=RETRIEVED,
                         status="derived"))
        o = wbv["oil"].get(m)
        rows.append(dict(group="fuel", item="oil", quantity="Crude oil Brent monthly mean",
                         value=round(o / r / MWH_PER_BBL, 3), low=None, high=None, unit="EUR/MWh_th", season=ms,
                         source=SRC_WB.format(col="Crude oil, Brent ($/bbl)") + f"; {o:.2f} USD/bbl; FX: ECB; "
                         "5.8 MMBtu/bbl = 1.6998 MWh/bbl (EIA convention; same as BBL_PER_MWH=0.5883 in scripts/build_monthly_prices.py)",
                         retrieved=RETRIEVED, status="derived"))
        if m in eua.index:
            e = eua.loc[m]
            rows.append(dict(group="co2", item="co2", quantity="EUA primary auction clearing price monthly mean",
                             value=round(e["mean"], 2), low=round(e["min"], 2), high=round(e["max"], 2), unit="EUR/t",
                             season=ms, source=SRC_EEX + f"; n={int(e['count'])} auctions; low/high = monthly min/max",
                             retrieved=RETRIEVED, status="ok"))
        else:
            rows.append(dict(group="co2", item="co2", quantity="EUA monthly mean", value=74.0, low=None, high=None,
                             unit="EUR/t", season=ms, source="fallback rule D3: 74 EUR/t (config.backcast.yaml baseline); "
                             "EEX 2025 auction file has no auctions this month", retrieved=RETRIEVED, status="derived"))
        rows.append(dict(group="fuel", item="lignite", quantity="lignite variable fuel cost (mining cost, constant)",
                         value=2.3, low=None, high=None, unit="EUR/MWh_th", season=ms, source=SRC_LIG,
                         retrieved=RETRIEVED, status="ok"))
    out_df = pd.DataFrame(rows, columns=["group", "item", "quantity", "value", "low", "high", "unit", "season",
                                         "source", "retrieved", "status"])
    out_df.to_csv(out, index=False)
    piv = out_df.pivot(index="season", columns="item", values="value")
    print(piv.to_string())


if __name__ == "__main__":
    main(*sys.argv[1:7])
