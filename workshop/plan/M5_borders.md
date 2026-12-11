# M5 – Import capability and export limit at the German borders

## Goal
Limit cross-border trade more realistically: lower import capability, and less export in hours with
high German renewable infeed (flow-based market coupling leaves less room then).

## Already there
- Cross-border branches of DE: 19 AC lines (AT 5, CH 2, CZ 2, DK 1, FR 2, LU 1, NL 4, PL 2), 2 DC links
  (BE, DK). All lines have `s_max_pu = 0.7`.
- In the market run, lines inside DE+LU become unlimited links (`merge_price_zone`); lines to
  neighbours stay lines with limits.
- Hook `data/custom_extra_functionality.py` (gets `snakemake.wildcards.variant`); it already holds a
  memory optimisation, keep it.
- Observed exchanges of the training weeks for checking: `workshop/interchange/2026-12-11_diagnostics/crossborder_*.csv`
  (positive = import into DE). M1 plots model vs observed per border.

## Tasks
1. **Import capability (4d):** in `calibrate()`, `n.lines.loc[crossborder, "s_max_pu"] = X_BORDER`
   (< 0.7, e.g. 0.5), cross-border = DE/LU on exactly one end. Interior lines stay 0.7. Note: `s_max_pu`
   is symmetric, so it caps export as well.
2. **Export limit (4c):** in `custom_extra_functionality`, per snapshot: DE+LU net export ≤ `E_max(t)`
   (sum of `Line-s` and `Link-p` over the cross-border branches, sign = export). Optionally net import
   ≤ `I_max(t)` for an asymmetric import limit.
   - Preferred source: JAO Publication Tool, flow-based **maximum net positions** of DE-LU per hour.
     Published before the auction, so allowed for the test week too. Fetch script with the same
     training-week windows; for the test week only these pre-auction limits, nothing observed.
   - Fallback rule: `E_max(t) = E0 − k · max(0, VRE_avail(t)/load(t) − θ)` with the model's own
     available VRE and load; `E0, k, θ` from published NTC values, not from observed flows.
   - Apply in both runs (schedules are fixed after the auction).
3. Constants (`X_BORDER`, `E0`, `k`, `θ`) at the top of `calibration.py` / the hook, with their source.
4. One change at a time: first 4d, rerun, score; then 4c, rerun, score. Rows in the score table.

## Done when
In the M1 flow plot net export ≤ `E_max(t)` in every hour; scores and NOTES.md written; committed, pushed.

## Caveats
NO and SE are not modelled, so the import balance cannot match fully. Do not sweep `X_BORDER` or `k`
against the training scores.
