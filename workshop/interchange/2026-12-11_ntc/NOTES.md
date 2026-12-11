# D6 – Published transfer capacities per German border (for B4 / M5)

**Question.** Published seasonal (winter Oct–Mar, summer Apr–Sep) transfer capacities DE–AT, BE, CH, CZ,
DK, FR, LU, NL, PL, both directions, and the implied `s_max_pu = 0.7 · min(1, NTC_min / model)` per border
and season.

**What was done.** ENTSO-E Transparency API without key: HTTP 401, not usable. TSO and regulator
publications: ElCom annual report 2025 (Swissgrid NTC, annual mean), Danish Energy Agency / Energinet
(nominal trade capacity 2025). Core borders (AT, BE, CZ, FR, NL, PL) are flow-based since 08.06.2022 and
have no NTC. The only per-border MW values are JAO MaxBex series (bulk data, excluded by the task). One
search for ACER/ENTSO-E per-border MW figures found nothing. DE–LU is one bidding zone, so it has no
cross-zonal capacity. Values were copied from the documents into `build_ntc.py`. No market data
was downloaded.

**Result.** Only CH and DK have published values, and neither source gives a seasonal value. DE–CH NTC
2025 annual mean is 1146 MW DE→CH and 3867 MW CH→DE. NTC_min is 1.146 GW against 14.0 GW in the model,
so `s_max_pu = 0.0573`, **far below 0.7**. DE–DK nominal capacity is 3500 MW (DK1 2500 + Kontek 600 +
Kriegers Flak 400), so `s_max_pu = 0.4375`. All other borders use the fallback 0.7 (`not_found`).

## Assumptions (for the register)
- A1: no seasonal NTC was found for CH or DK. The annual value is used for both winter and summer
  (fallback in M5_borders.md: "annual value, noted as such").
- A2: the CH value is the 2025 annual mean, which includes September 2025. NTCs are pre-auction trade
  limits, which AGENTS.md allows. No month-wise CH value was available, so a value excluding September
  could not be formed.
- A3: DK uses the nominal capacity, not the hourly NTC. The table is labelled "import capacity" (into DK),
  and the DE direction is assumed to be the same. Energinet planning assumptions also list DK1–DE as
  2500 MW in both directions. The same DEA report gives an average usable share of Danish border
  capacity in 2023 of 81.1 % (export) and 85.5 % (import). Not applied.
- A4: the ElCom map shows arrows on the image: Swiss import from DE (DE→CH, downward) is 1146 MW, export
  to DE (CH→DE, upward) is 3867 MW. This direction reading is my interpretation of the arrow glyphs.
- A5: test week 15–21 Sept falls in **summer** (Apr–Sep), per the task definition. Both sources are
  annual, so the season makes no difference here.
- A6: because `s_max_pu` applies in both directions, the CH factor from NTC_min also caps CH→DE at about
  0.8 GW, against a published 3.9 GW. The group should decide whether to use the minimum or, for example,
  the mean of the two directions (the task rule says min).

## Gaps (`not_found`, fallback 0.7)
DE–AT, DE–BE, DE–CZ, DE–FR, DE–NL, DE–PL: flow-based, no NTC. JAO MaxBex is excluded, and no ACER
per-border MW value was found. DE–LU: same bidding zone, so the concept does not apply.

## Test-week guard
No September data was fetched. The ElCom map (p. 4) also shows observed 2025 annual energy flows in TWh.
These include September and were **not used**.

## Files
- `build_ntc.py` – transcribed values and calculation (`pixi run python -I build_ntc.py <outdir>`)
- `ntc_seasonal.csv` – border, direction, season, MW, source, status
- `ntc_vs_model.csv` – NTC_min, model GW, `s_max_pu` per border and season, flag
- `raw/` (git-ignored): `elcom_2025_overview.pdf`, `dea_7817.pdf`, text extracts

Sources (retrieved 2026-12-11):
- ElCom, "ElCom in 2025: A brief overview", p. 4, https://www.elcom.admin.ch/fileservice/sdweb-docs-prod-elcomadminch-files/files/2026/05/06/8474810a-9e4c-4d40-9230-331af1f81567.pdf
- Danish Energy Agency, "Danish electricity market implementation plan", Sept 2025, p. 38 Table 5, https://ens.dk/media/7817/download
