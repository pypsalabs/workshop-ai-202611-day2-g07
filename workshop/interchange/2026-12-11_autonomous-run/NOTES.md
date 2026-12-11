# AUTO run 2026-12-11, interrupted (API budget used up)

Started 11:35 UTC. Interrupted at about 12:05 UTC: the API budget ran out (HTTP 422 "Budget has
been exceeded"), and the subagent for the offshore chain S1a–S2 stopped. No BERICHT.md was written.

| Unit | Status |
|---|---|
| Precondition, register (A001–A103), method sheets M2c + B3/B6 | done, pushed |
| Data D1–D8 | done, pushed (gaps: seasonal thermal availability, NTC only CH/DK) |
| Validation weeks with the starting state | done, pushed (daily price MAE 21.8 EUR/MWh) |
| B1 M3b | done, reviewed (no critical findings), pushed |
| M2c S0 | rejected by rule (c), pushed |
| B2 M4.1 prices | run + diagnostics + score row, committed locally; review done (critical: October weeks fail -> resolved by group decision G1, October not needed; waste CO2 -> G2); not pushed |
| Group decisions G1–G7 | `DECISIONS_GROUP.md`, register A105–A112 (not committed: shell blocked by permission mode) |
| validate.py | 3 validation weeks / 21 days (G1); start state must be recomputed |
| B2a waste must-run (G2) | re-solved on B4 (`B2a_on_B4/`), reviewed; waste 3.1 GW constant, utilisation factor open (A141) |
| validate.py tie fix (review finding B1, medium) | committed locally |
| B3 | started (`workshop/powerplants_de_b3.csv`, not committed), no run |
| M2c S6 onshore | evaluated; rejected by rule (chain = S6a, RMSE 3.87 vs 2.36 GW, fails a,b,c); f_on stays. S6b fails a,b,c; S6c d at bound (d) |
| M2c S1–S5, S8 offshore | not done (subagent stopped by budget) |
| B4 NTC (market run) | done, reviewed, pushed; B2a, B3, B4b, B5–B8, wind next |

Order from here (group decision G3 added B4b):
B2a waste must-run → B3 cost steps → B4 official NTC per direction (CH, DK; others 0.7) →
**B4b hourly PTDF-based market coupling**: nodal PTDF of the grid model (high resolution, every
line), aggregated to zonal PTDFs per hour with GSKs from that hour's renewable feed-in and load
per node, critical branches = cross-border lines and their RAM; compared with B4 on the validation
weeks by rule 0d (method sheet first) → B5 → B6 (CHP share = lower bound, G6) → B7 → B8 (bidding
floor by §51 EEG / Solarspitzengesetz, G4) → B9 (C_REDISP 595, G5) → wind adoption (S6d simplified
onshore option, G7; offshore chain S1 still open) → closing documents.

Open review findings B1 (minor): B1 NOTES should say "grid-caused (grid − market)" and cite
the M2.3 metrics.csv for load shedding; with B8, call `protect_solar_in_grid_run` last.

## Zusammenführung mit C1/C2 (2026-12-11, ~14:20 UTC)

u14 hat C1 (keine Leitungsverluste), C2 (Netzlauf = Redispatch des Marktlaufs, Solar-Regel B1 darin,
Wind/Laufwasser/Biomasse +300 EUR/MWh) und den M5-Plan (Handelsgrenzen nur im Marktlauf) gepusht. Die
lokalen AUTO-Commits sind darauf rebased: `calibration.py` = C2 plus `set_running_costs` (B2) und
`waste_must_run` (B2a) hinter Schaltern `STEPS`; `protect_solar_in_grid_run` bleibt entfernt. Die
B2/B2a-Zeilen der Punktetabelle sind als „vor C1/C2 gemessen“ markiert und werden neu gerechnet:
Start auf C1/C2 (mit Validierung) → B2 → B4 → B2a → B3 → B4b → B5 → B6 → B7 → B8 → Wind.
B1 und B9 sind durch C2 erledigt bzw. überholt (B9: 300 vs. G5 595 offen für die Gruppe). Register A114–A119.
