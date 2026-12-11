# B4 (M5): published NTC per direction, market run only

**Question.** After C2 the market run could load all border lines at once; the grid run then had to
countertrade 1.4 TWh in the June week. Group decision G3: official NTC first.

**Change.** `ntc_border_limits` in `workshop/calibration.py` (market run, last step) writes the branches
and signs of the CH and DK borders to `n.meta["b4_ntc"]`; `add_ntc_limits` in
`data/custom_extra_functionality.py` adds `−NTC_import ≤ Σ σ·flow ≤ NTC_export` per snapshot. Values
from `workshop/ntc_seasonal_2025.csv` (D6): CH 1146 MW export / 3867 MW import (ElCom 2025, annual mean),
DK 3500 MW both directions (Energistyrelsen 2025: DK1 2500 + Kontek 600 + Kriegers Flak 400; the model has
no DK2 branch, so the full 3500 limits line 207 plus the DK1 DC link). Other borders: no published NTC
(flow-based), unchanged at 0.7. Grid run unchanged. Method: `method_B4/METHOD.md` section 1.

**Checks (review, from the solved market networks).** No violation: E_CH spans exactly −3867…1146 MW in
both weeks, E_DK −3500…3500 (Jan) and −3500…2999 (Jun). Hours at a limit: CH June 60 export / 145 import,
January 80 / 78; DK January 76. `b4_ntc` is in `solved_market.nc`, not in `solved_grid.nc`. Energy balance
0 MW in both runs (diagnostics).

**Result** (`summary.csv`, `diag/`; training scores reported, not used): price MAE Jan 25.2, Jun 19.0
(B2: 25.2 / 20.5); curtailment MAE 22.4 / 49.9 GWh/d (B2: 19.1 / 66.4); June curtailment 693 → 577 GWh
(observed 230). Countertrade June 1.38 → 0.87 TWh, January 0.48 unchanged. Countertrade is summed over all
solved hours including the two lead-in days (METHOD.md 1.5 asks for week hours only; consistent across
rows, noted in the register A140).
