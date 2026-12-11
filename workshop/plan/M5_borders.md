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

## Group input (2026-12-11, after M1)
- **Do not match the observed flows per border.** Reduce transfer capability instead, with a rule based
  on how coarsely each neighbour is resolved: fewer buses → less transfer capacity. Reason: with few
  buses, the neighbour's internal grid has no limits, so the sum of interconnector ratings is fully usable,
  which overestimates exchange. Avoids overfitting to the training-week flows.
- Facts checked in the baseline network: buses per neighbour FR 4; AT, CH, CZ, DK, NL, PL 3; BE 2; LU 1
  (DE 100). Usable capacity (`s_nom·s_max_pu`) DE borders, GW: CH 14.0, NL 9.5, AT 7.0, DK 5.6, PL 4.9,
  CZ 4.8, FR 4.4, LU 2.8, BE 1.0 (DC).
- **Open, to decide at the start of M5:** the bus count varies only between 2 and 4 across the
  neighbours that matter, so a rule in bus count alone acts almost like one uniform `X_BORDER`. It
  would not separate CH (14 GW in the model, a few GW of real transfer capacity) from FR. Whatever the
  form, the slope of the rule must come from data other than the observed flows. Candidates:
  (a) `s_max_pu = f(buses of the neighbour)`, `f` fitted to published NTC / flow-based capacities across
      borders (pre-auction data, allowed for every week);
  (b) per-border scaling to published NTC directly (also not overfitting, since NTCs are not outcomes);
  (c) rule in bus count combined with interconnector rating per bus.
- **Decided (2026-12-11): option (b).** The rule acts on `s_max_pu` (and `p_max_pu` of the DC link to BE),
  per border, not on GW, and should only reduce it a little below the default 0.7:
  `s_max_pu[border] = 0.7 · min(1, NTC_published[border] / usable_model[border])`, the same value for all
  lines of a border, interior lines unchanged. Source of `NTC_published`: published pre-auction
  capacities (ENTSO-E / TSO NTC, or JAO flow-based limits); note the source and the period in
  `calibration.py`. Fixed values for all weeks (no sweep against training scores).
- **Priority (2026-12-11): the published seasonal values win.** Use the published NTC for **winter** and
  **summer** separately and pick the season by the week's date: January week → winter, June week → summer,
  test week 15–21 Sep → the season its publication assigns September to (usually summer, Apr–Sep; check
  the source's definition). Where the published value requires a large cut (likely CH), it still applies:
  the published value takes precedence over "only a little". Show the factor per border and season anyway.
  Fallback only if no seasonal value is published for a border: the annual value, noted as such.

## Adaptations after M1 (2026-12-11)
- **M5b (flow-based market coupling)** follows M5 and supersedes the export limit of task 2 for the
  Core borders if adopted; the seasonal NTC of task 1 stays for CH and DK and as the base case of M5b.
- Inputs (seasonal NTC per border) come from D5 (`D_sources_M4_M5_M3.md`).
- Checks in the M1 report (not fit targets): June export to CZ (−619 vs −114 GWh) and PL (−714 vs −44);
  sign of CH in June (model +406, observed −46); NL in January (−572 vs −90).
- NO and SE (~150 GWh/week observed import) stay a known limit: feeding in their observed flows would use
  outcomes, which is forbidden for the test week.
- Runs before M3 (adopted 2026-12-11): 3rd in the run order, after M2 and M4.

## Adaptation after C2 (2026-12-11): trade limits in the market run only
Since C2 the grid run is a redispatch of the market run (`backcast: redispatch` in the config,
`apply_redispatch` in `scripts/backcast/solve_week.py`): neighbours, links leaving DE-LU and storage keep
their market schedule. An NTC or flow-based limit is a **trade** limit, not a physical rating. Applied
to the lines of the grid run it would throttle physical (and loop) flows and create congestion that
does not exist. Therefore:
- Every limit of this step acts **only when `variant == "market"`**. The grid run keeps the physical
  rating (`s_max_pu` 0.7) and receives the traded volumes through the fixed schedules.
- This is the one deliberate exception to "everything in `calibrate()` is the same in both runs"; it is
  exactly the difference between the two runs (market sees trade limits, grid sees physics).
- Why it is urgent: in C2, with Germany as one copper-plate node and physical border lines, the market
  run loads up to 20 border lines at their limit at the same time (50 to 99 % of hours in June). The
  physical grid cannot carry that pattern; the grid run then countertrades 1.4 TWh in the June week
  (0.3 TWh in January). Realistic trade limits should bring this down; check the countertrade volume
  (`carrier == "countertrade"` in `solved_grid.nc`) after each change of this step.

## Tasks
1. **Import capability (4d):** in `calibrate()`, **market run only**,
   `n.lines.loc[crossborder, "s_max_pu"] = X_BORDER`
   (< 0.7, e.g. 0.5), cross-border = DE/LU on exactly one end. Interior lines stay 0.7. Note: `s_max_pu`
   is symmetric, so it caps export as well. Grid run: unchanged (see the adaptation after C2).
2. **Export limit (4c):** in `custom_extra_functionality`, per snapshot: DE+LU net export ≤ `E_max(t)`
   (sum of `Line-s` and `Link-p` over the cross-border branches, sign = export). Optionally net import
   ≤ `I_max(t)` for an asymmetric import limit.
   - Preferred source: JAO Publication Tool, flow-based **maximum net positions** of DE-LU per hour.
     Published before the auction, so allowed for the test week too. Fetch script with the same
     training-week windows; for the test week only these pre-auction limits, nothing observed.
   - Fallback rule: `E_max(t) = E0 − k · max(0, VRE_avail(t)/load(t) − θ)` with the model's own
     available VRE and load; `E0, k, θ` from published NTC values, not from observed flows.
   - Apply in the market run only; since C2 the grid run inherits the resulting schedules (they are
     fixed after the auction), so the limit holds there without a constraint of its own.
3. Constants (`X_BORDER`, `E0`, `k`, `θ`) at the top of `calibration.py` / the hook, with their source.
4. One change at a time: first 4d, rerun, score; then 4c, rerun, score. Rows in the score table.

## Done when
In the M1 flow plot net export ≤ `E_max(t)` in every hour; countertrade volume of the grid run
reported per week; scores and NOTES.md written; committed, pushed.

## Caveats
NO and SE are not modelled, so the import balance cannot match fully. Do not sweep `X_BORDER` or `k`
against the training scores.
