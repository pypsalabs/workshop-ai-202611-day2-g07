# Diagnostics (in progress, macro step M1, `workshop/plan/M1_diagnostics.md`)

**Question:** How do inputs, generation mix, curtailment by technology, prices and cross-border
exchanges of the market and grid runs compare with observed data in the training weeks?

**Done so far:** `fetch_crossborder.py` (run with `pixi run python -I ...`) fetches observed exchanges
of DE from Energy-Charts (no token) for the training weeks + lead-in only, with a guard against
September: `/cbpf` physical flows, `/cbet` scheduled commercial exchanges. Raw JSON in `raw/`
(not committed). `diagnostics.py` is still to be written.

**Result:** 219 hourly rows per week, no gaps. Sign: positive = import into DE (checked on 6 Jan 2025
12:00 UTC: export ~10 GW, sum −10). Mean net position: Jan −2.35 GW physical / −1.79 commercial
(net export); Jun −0.66 / −0.10. NO and SE are observed but not in the model.

**Files:** `crossborder_{physical,commercial}_<monday>.csv` (GW, hourly UTC, one column per neighbour + `sum`).
