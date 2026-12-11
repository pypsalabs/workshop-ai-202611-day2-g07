# D7 – How German renewables are marketed (for B8 / M3a, B9 / M3b)

**Question.** Fixed-tariff vs direct-marketing shares per technology, market premiums 2025 as a range,
Solarspitzengesetz rules, Redispatch 2.0 minimum factor, and conventional redispatch cost → `C_REDISP`.

**What was done.** Downloaded the TSOs' "EEG-Finanzierungsbedarf 2025" (25.10.2024, forecast for 2025)
and extracted the tables with pdftotext. Monthly market values 2025 come from Solarserver articles (TSO
values), checked for Jan, Feb, May and Jun. Redispatch figures come from SMARD/BNetzA and pv magazine.
All values are copied into `build_res_marketing.py`, which writes `res_marketing.csv`.

**Result.** By capacity at end of 2025 (forecast): onshore wind 0.8 % fixed tariff (79.5 % market
premium, 99.2 % direct marketing), offshore 0 % fixed, solar 58.9 % fixed (34.9 % market premium, 6.2 %
other direct marketing). Market premium 2025 (mean applicable value minus monthly market values,
Jan–Jul, Oct, Nov), in EUR/MWh: onshore 0–33.8 (mid 16.9), offshore 52.9–112.0 (mid 82.4), solar
10.8–107.5 (mid 59.2). The TSO forecast of the mean premium per MWh is 5.6 / 81.2 / 61.8.
`C_REDISP` = 10 × 49.4–69.5 EUR/MWh = **494–695 EUR/MWh (mid 595)**.

## Rules (Solarspitzengesetz, in force 25.02.2025)
- §51 EEG: new plants from 25.02.2025 (≥ 2 kW; < 100 kW only after a smart meter is installed) receive
  no payment (applicable value = 0) in every quarter hour with a negative day-ahead price. They are
  compensated by a longer support period (§51a). Existing plants keep their old rules.
- §9 EEG: new small PV in the fixed tariff without a smart meter or control box may feed in at most
  60 % of its rated power. Not applied in direct marketing.
- Model consequence: the market-premium segment bids at −premium only while prices are ≥ 0. For new
  plants, and for older ones under the older §51 duration rule, the premium falls to 0 at negative
  prices. The real bid floor is therefore closer to 0 than to −premium. Flag for B8.

## Assumptions (for the register)
- R1: shares are capacity shares at end of 2025 from the TSO forecast of Oct 2024, not measured 2025
  values. Fixed tariff includes expired plants (912 MW solar). In energy terms (same source, p. 6), the
  solar fixed-tariff share including self-consumption is (44.36 + 0.81 + 13.52) / 95.10 TWh = 61.7 %;
  without self-consumption it is 47.5 %.
- R2: the premium range uses the **mean** applicable value of all market-premium plants (p. 7) against
  the monthly market values. Individual plants differ, and onshore is often at 0 because many
  applicable values are below the market value. The premium is clipped at ≥ 0.
- R3: monthly market values for Aug and Dec 2025 were not used (not found / not searched). Sep 2025 and
  the 2025 annual market values were **excluded** because they contain the test week. A search result
  displayed them, but they were not used.
- R4: November values are rounded (Next Kraftwerke). Solarserver is counted as one source across its
  monthly articles.
- R5: conventional redispatch cost = cost of conventional redispatch ÷ adjusted feed-in of market
  plants, preliminary 2024 (49.4) and 2023 (69.5). It counts up and down adjustments together, so the
  cost per MWh of a single direction may be higher. The 2024 revision of 30.03.2026 (1233 MEUR) has no
  volume in the hit and was not used.
- R6: minimum factor 10 (renewables) / 5 (CHP): BNetzA decision PGMF-8116-EnWG §13j (Nov 2020), as
  reported by pv magazine. The decision text itself was not opened.

## Gaps (`not_found`)
- Monthly market values for Aug and Dec 2025.
- §51 EEG 2023 duration rule for older plants (number of consecutive negative hours).

## Files
- `build_res_marketing.py`, `res_marketing.csv` (schema plus per-month market values as `season = YYYY-MM`)
- `raw/` (git-ignored): `eeg_fb_2025.pdf`, `eeg_fb_2025.txt`

Sources (retrieved 2026-12-11):
- EEG-Finanzierungsbedarf 2025, pp. 5–8: https://www.netztransparenz.de/xspproxy/api/staticfiles/ntp-relaunch/dokumente/erneuerbare%20energien%20und%20umlagen/eeg/20241025%20ver%C3%B6ffentlichung%20eeg-finanzierungsbedarf%202025.pdf
- Solarserver monthly market values: https://www.solarserver.de/2025/02/12/monatsmarktwert-solar-steigt-im-januar-2025-auf-115-cent/ , https://www.solarserver.de/2025/03/07/monatsmarktwert-solar-februar-bei-111-cent-pro-kilowattstunde , https://www.solarserver.de/2025/04/08/monatsmarktwert-solar-im-maerz-halbiert , https://www.solarserver.de/2025/06/10/monatsmarktwert-solar-im-mai-weiter-gesunken-2/ (Apr as previous month), https://www.solarserver.de/2025/07/09/monatsmarktwert-solar-rutscht-im-juni-weiter-ab/ , https://www.solarserver.de/2025/08/08/monatsmarktwert-solar-im-juli-deutlich-angestiegen , https://www.solarserver.de/2025/11/10/monatsmarktwert-solar-im-oktober-weiter-angestiegen/
- Next Kraftwerke, November 2025: https://www.next-kraftwerke.de/energie-blog/strommarkt-november-2025
- SMARD, Netzengpassmanagement 2024: https://www.smard.de/page/home/topic-article/444/216636/volumen-und-kosten-gesunken
- pv magazine, 30.11.2020, minimum factors: https://www.pv-magazine.de/2020/11/30/bundesnetzagentur-redispatch-2-0-konkretisiert-mit-mindestfaktoren-den-einspeisevorrang-fuer-erneuerbare/
- co2online, Solarspitzengesetz: https://www.co2online.de/modernisieren-und-bauen/photovoltaik/solarspitzengesetz/
