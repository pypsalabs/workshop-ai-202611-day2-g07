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
| B2 M4.1 prices | run + diagnostics + score row, **committed locally, review missing, not pushed** |
| validate.py tie fix (review finding B1, medium) | committed locally |
| B3 | started (`workshop/powerplants_de_b3.csv`, not committed), no run |
| M2c S6 onshore | evaluated; rejected by rule (chain = S6a, RMSE 3.87 vs 2.36 GW, fails a,b,c); f_on stays. S6b fails a,b,c; S6c d at bound (d) |
| M2c S1–S5, S8 offshore | not done (subagent stopped by budget) |
| B4–B9, wind adoption | not done (budget) |

Open review findings B1 (minor): B1 NOTES should say "grid-caused (grid − market)" and cite
the M2.3 metrics.csv for load shedding; with B8, call `protect_solar_in_grid_run` last.
