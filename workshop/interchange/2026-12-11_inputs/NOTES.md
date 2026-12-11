# Inputs: installed capacity in Germany and wind/solar availability in the training weeks

**Question:** What fleet does the model have in Germany, and how much wind and solar is available
in the two training weeks?

**Done:** `plot_inputs.py` (run from repo root). Numbers from `n.statistics` on the baseline
`solved_grid.nc` of each week: `installed_capacity` for the fleet; availability per hour =
`supply` + `curtailment` (= `p_max_pu * p_nom`), scored week only (Mon 00:00 to Sun 24:00 Berlin).
PyPSA's built-in `n.statistics.<metric>.plot` was tried and dropped: MW only, `storage=True` hides
generators, and there is no availability statistic.

**Result:**
- DE capacity (GW): solar 109.5, onshore 65.9, gas 35.5, coal 15.3, lignite 15.0, biomass+waste 12.1,
  offshore 9.5, PHS 7.4, hydro 4.4, oil 3.6.
- Mean availability, capacity factor in brackets:

  | Week | Offshore | Onshore | Solar | Total |
  |---|---|---|---|---|
  | 6 to 12 Jan | 6.4 GW (0.67) | 29.5 GW (0.45) | 4.4 GW (0.04) | 40 GW, peak 76 |
  | 23 to 29 Jun | 6.7 GW (0.71) | 17.9 GW (0.27) | 20.0 GW (0.18) | 45 GW, peak 99 |

- Offshore sits flat near 8.4 of 9.5 GW (~0.89) for days in both weeks; this matches the known
  "offshore far too high" issue (BACKCAST.md, wind lead). Onshore peaks at ~56 GW (0.85) on 6 Jan.

**Files:** `capacity_DE.{png,pdf}`, `capacity_DE_gw.csv`,
`availability_DE_training_weeks.{png,pdf}`, `availability_DE_training_weeks_gw.csv` (hourly, GW, Berlin time).
